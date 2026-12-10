#!/usr/bin/env python3
"""Stage-Gate quality checker and state machine controller for Harness v2.0 (Pack & Track aware)."""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set

from harness_core import (
    PROJECTS_DIR,
    RTM_REQUIRED_COLUMNS,
    STAGE_IDS,
    TRACKS,
    extract_ids,
    get_active_stages,
    get_next_active_stage,
    get_project_pack_id,
    get_project_track,
    load_pack,
    now_iso,
)

STAGE_ORDER = STAGE_IDS

TESTCASE_REQUIRED_COLUMNS = [
    "tc_id",
    "fr_id",
    "module",
    "scenario_type",
    "priority",
    "title",
    "preconditions",
    "steps",
    "expected_result",
    "role_terminal",
    "status",
]

BLOCKING_PLACEHOLDER_PATTERNS = [
    (r"\{\{[^}\n]+\}\}", "unresolved template placeholder {{...}}"),
    (r"\bTBD\b", "TBD marker"),
    (r"\bTODO\b", "TODO marker"),
    (r"待填写", "待填写 placeholder"),
    (r"待补充", "待补充 placeholder"),
    (r"\[请填写[^\]]*\]", "[请填写...] placeholder"),
]

ASSUMPTION_PATTERN = re.compile(r"\[(?:待确认|默认假设[^\]]*)\]")


def bump_version(current: Optional[str], freeze: bool = False) -> str:
    if not current:
        return "v1.0" if freeze else "v0.1"
    m = re.match(r"^v(\d+)\.(\d+)$", current.strip())
    if not m:
        return "v1.0" if freeze else "v0.1"
    major, minor = int(m.group(1)), int(m.group(2))
    if freeze:
        if major == 0:
            return "v1.0"
        return f"v{major}.{minor}"
    return f"v{major}.{minor + 1}"


def extract_headings(md_text: str) -> List[str]:
    headings = []
    in_code = False
    for line in md_text.splitlines():
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if not in_code:
            m = re.match(r"^#{1,6}\s+(.+)$", line.strip())
            if m:
                headings.append(m.group(1).strip())
    return headings


def check_placeholders(text: str, rel_label: str, errors: List[str], warnings: List[str]) -> None:
    lines = text.splitlines()
    in_code = False
    found_hits = []
    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code = not in_code
            continue
        for pat, desc in BLOCKING_PLACEHOLDER_PATTERNS:
            if in_code and not pat.startswith(r"\{\{"):
                continue
            if re.search(pat, line):
                found_hits.append(f"L{idx}({desc})")
                break
    if found_hits:
        sample = ", ".join(found_hits[:5])
        extra = f" (+{len(found_hits) - 5} more)" if len(found_hits) > 5 else ""
        errors.append(f"{rel_label}: 存在未清理占位符 -> {sample}{extra}")

    assumptions = ASSUMPTION_PATTERN.findall(text)
    if assumptions:
        warnings.append(
            f"{rel_label}: 包含 {len(assumptions)} 处 [待确认/默认假设] 标记，请在评审卡中提示 PM 确认。"
        )


def check_required_headings(
    md_text: str, stage: str, rel_label: str, pack: dict, errors: List[str]
) -> None:
    headings = extract_headings(md_text)
    required_groups = pack.get("stage_required_headings", {}).get(stage, [])
    for kw_group in required_groups:
        if not any(any(kw.lower() in h.lower() for kw in kw_group) for h in headings):
            errors.append(
                f"{rel_label}: 缺少必填章节（pack={pack['pack_id']}，需包含关键词之一: {' / '.join(kw_group)}）"
            )


def load_rtm(project_dir: Path, errors: List[str]) -> List[Dict[str, str]]:
    rtm_path = project_dir / "rtm.csv"
    if not rtm_path.exists():
        errors.append("缺少端到端追溯矩阵文件 rtm.csv")
        return []
    with rtm_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            errors.append("rtm.csv 表头为空")
            return []
        missing_cols = [c for c in RTM_REQUIRED_COLUMNS if c not in reader.fieldnames]
        if missing_cols:
            errors.append(f"rtm.csv 缺少必填列: {', '.join(missing_cols)}")
            return []
        return [
            {k: (v or "").strip() for k, v in row.items()}
            for row in reader
            if any((v or "").strip() for v in row.values())
        ]


def check_stage_00(
    project_dir: Path, state: dict, pack: dict, errors: List[str], warnings: List[str], metrics: dict
) -> None:
    p = project_dir / "00_intake.md"
    if not p.exists():
        errors.append("缺少 00_intake.md")
        return
    text = p.read_text(encoding="utf-8")
    min_len = 120 if get_project_track(state) == "lite" else 150
    if len(text.strip()) < min_len:
        errors.append(f"00_intake.md 内容过短（<{min_len} 字符），请完善业务痛点采集。")
    check_required_headings(text, "00_intake", "00_intake.md", pack, errors)
    check_placeholders(text, "00_intake.md", errors, warnings)
    pains = sorted(extract_ids(text, "PAIN"))
    metrics["pain_count"] = len(pains)
    if not pains:
        errors.append("00_intake.md 未定义任何痛点编号（格式如 PAIN-01）。")

    if get_project_track(state) == "lite":
        frs = sorted(extract_ids(text, "FR"))
        metrics["lite_fr_count"] = len(frs)
        if not frs:
            warnings.append("Lite 模式建议在 00_intake.md 中直接列出 P0 功能编号（FR-001...）并登记到 rtm.csv。")


def check_stage_01(
    project_dir: Path, state: dict, pack: dict, errors: List[str], warnings: List[str], metrics: dict
) -> None:
    brd_path = project_dir / "01_brd.md"
    if not brd_path.exists():
        errors.append("缺少 01_brd.md")
        return
    brd_text = brd_path.read_text(encoding="utf-8")
    if len(brd_text.strip()) < 300:
        errors.append("01_brd.md 内容过短（<300 字符），不符合商业需求文档要求。")
    check_required_headings(brd_text, "01_brd", "01_brd.md", pack, errors)
    check_placeholders(brd_text, "01_brd.md", errors, warnings)

    brs = sorted(extract_ids(brd_text, "BR"))
    metrics["br_count"] = len(brs)
    if not brs:
        errors.append("01_brd.md 未定义任何商业需求编号（格式如 BR-01）。")

    intake_path = project_dir / "00_intake.md"
    if intake_path.exists() and "00_intake" in get_active_stages(state):
        intake_pains = extract_ids(intake_path.read_text(encoding="utf-8"), "PAIN")
        brd_pains = extract_ids(brd_text, "PAIN")
        missing_pains = sorted(intake_pains - brd_pains)
        if missing_pains:
            errors.append(
                f"痛点未闭环: 00_intake.md 中的 {', '.join(missing_pains)} 未在 01_brd.md 中承接或说明排除。"
            )

    rtm_rows = load_rtm(project_dir, errors)
    rtm_brs = {r["br_id"] for r in rtm_rows if r.get("br_id")}
    missing_rtm_brs = sorted(set(brs) - rtm_brs)
    if missing_rtm_brs:
        errors.append(f"RTM 缺失: 01_brd.md 中的 {', '.join(missing_rtm_brs)} 未登记到 rtm.csv。")
    metrics["rtm_br_covered"] = len(set(brs) & rtm_brs)


def check_stage_02(
    project_dir: Path, state: dict, pack: dict, errors: List[str], warnings: List[str], metrics: dict
) -> None:
    prd_path = project_dir / "02_prd.md"
    if not prd_path.exists():
        errors.append("缺少 02_prd.md")
        return
    prd_text = prd_path.read_text(encoding="utf-8")
    if len(prd_text.strip()) < 500:
        errors.append("02_prd.md 内容过短（<500 字符），不符合工程级 PRD 要求。")
    check_required_headings(prd_text, "02_prd", "02_prd.md", pack, errors)
    check_placeholders(prd_text, "02_prd.md", errors, warnings)

    frs = sorted(extract_ids(prd_text, "FR"))
    rules = sorted(extract_ids(prd_text, "RULE"))
    metrics["fr_count"] = len(frs)
    metrics["rule_count"] = len(rules)
    if not frs:
        errors.append("02_prd.md 未定义任何功能需求编号（格式如 FR-001）。")
    if not rules:
        warnings.append("02_prd.md 未显式编号业务规则（建议使用 RULE-001 格式以利研发与测试追溯）。")

    if "```mermaid" not in prd_text:
        if pack.get("require_mermaid_in_prd", True):
            errors.append("02_prd.md 缺少 Mermaid 业务流程图或状态机图（```mermaid）。")
        else:
            warnings.append("建议在 02_prd.md 中补充 Mermaid 流程图或用户路径图。")

    rtm_rows = load_rtm(project_dir, errors)
    rtm_frs = {r["fr_id"] for r in rtm_rows if r.get("fr_id")}
    missing_rtm_frs = sorted(set(frs) - rtm_frs)
    if missing_rtm_frs:
        errors.append(f"RTM 缺失: 02_prd.md 中的 {', '.join(missing_rtm_frs)} 未登记到 rtm.csv。")

    active = get_active_stages(state)
    brd_path = project_dir / "01_brd.md"
    if "01_brd" in active and brd_path.exists():
        brd_brs = extract_ids(brd_path.read_text(encoding="utf-8"), "BR")
        covered_brs = {r["br_id"] for r in rtm_rows if r.get("br_id") and r.get("fr_id")}
        unmapped_brs = sorted(brd_brs - covered_brs)
        if unmapped_brs:
            errors.append(
                f"BR -> FR 断链: {', '.join(unmapped_brs)} 在 rtm.csv 中未映射到任何 FR-XXX。"
            )
        metrics["br_to_fr_coverage"] = (
            f"{len(brd_brs & covered_brs)}/{len(brd_brs)}" if brd_brs else "0/0"
        )
    elif "00_intake" in active and (project_dir / "00_intake.md").exists():
        # Standard track (skipped BRD): verify PAIN -> FR closure directly
        intake_pains = extract_ids((project_dir / "00_intake.md").read_text(encoding="utf-8"), "PAIN")
        covered_pains = {
            pid
            for r in rtm_rows
            if r.get("fr_id")
            for pid in re.findall(r"PAIN-\d+", r.get("pain_id", ""))
        } | extract_ids(prd_text, "PAIN")
        missing_pains = sorted(intake_pains - covered_pains)
        if missing_pains:
            warnings.append(
                f"跳过 BRD 模式下，00_intake.md 中的 {', '.join(missing_pains)} 尚未在 02_prd.md/rtm.csv 中关联。"
            )


def check_stage_03(
    project_dir: Path, state: dict, pack: dict, errors: List[str], warnings: List[str], metrics: dict
) -> None:
    proto_dir = project_dir / "03_prototype"
    index_path = proto_dir / "index.html"
    if not index_path.exists():
        errors.append("缺少高保真交互原型入口文件 03_prototype/index.html")
        return
    html_text = index_path.read_text(encoding="utf-8")
    if len(html_text.strip()) < 500:
        errors.append("03_prototype/index.html 内容过短（<500 字符），疑似空壳页面。")
    lower_html = html_text.lower()
    if "<html" not in lower_html or "<body" not in lower_html:
        errors.append("03_prototype/index.html 缺少标准 <html> 或 <body> 结构。")
    check_placeholders(html_text, "03_prototype/index.html", errors, warnings)

    for attr_val in re.findall(r"""(?:src|href)\s*=\s*["']([^"']+)["']""", html_text):
        v = attr_val.strip()
        if not v or v.startswith(("#", "http://", "https://", "//", "data:", "mailto:", "javascript:", "${")):
            continue
        clean_v = v.split("?", 1)[0].split("#", 1)[0]
        if clean_v and not (proto_dir / clean_v).exists():
            errors.append(f"03_prototype/index.html 引用了不存在的本地资源: {v}")

    readme_path = proto_dir / "README.md"
    combined_proto_text = html_text
    if readme_path.exists():
        readme_text = readme_path.read_text(encoding="utf-8")
        check_placeholders(readme_text, "03_prototype/README.md", errors, warnings)
        combined_proto_text += "\n" + readme_text
    else:
        warnings.append("建议补充 03_prototype/README.md 说明原型打开方式、角色切换与 UI-XXX 映射。")

    ui_ids = sorted(extract_ids(combined_proto_text, "UI"))
    metrics["ui_count"] = len(ui_ids)
    if not ui_ids:
        errors.append("03_prototype 中未标注任何视图编号（格式如 UI-001）。")

    rtm_rows = load_rtm(project_dir, errors)
    fr_rows = [r for r in rtm_rows if r.get("fr_id")]
    if not fr_rows and get_project_track(state) == "lite":
        warnings.append("Lite 模式尚未在 rtm.csv 中登记 FR-XXX 行，建议补充核心 MVP 功能与 UI-XXX 映射。")
        metrics["fr_to_ui_coverage"] = "N/A(lite)"
        return

    p0_missing_ui = [
        r["fr_id"]
        for r in fr_rows
        if r.get("priority", "").upper() == "P0" and not r.get("ui_id")
    ]
    non_p0_missing_ui = [
        r["fr_id"]
        for r in fr_rows
        if r.get("priority", "").upper() != "P0" and not r.get("ui_id")
    ]
    if p0_missing_ui:
        errors.append(
            f"P0 需求缺少原型映射 (rtm.csv ui_id 为空): {', '.join(sorted(set(p0_missing_ui)))}"
        )
    if non_p0_missing_ui:
        warnings.append(
            f"非 P0 需求未标注原型视图: {', '.join(sorted(set(non_p0_missing_ui)))}"
        )
    covered = sum(1 for r in fr_rows if r.get("ui_id"))
    metrics["fr_to_ui_coverage"] = f"{covered}/{len(fr_rows)}" if fr_rows else "0/0"


def check_stage_04(
    project_dir: Path, state: dict, pack: dict, errors: List[str], warnings: List[str], metrics: dict
) -> None:
    tc_dir = project_dir / "04_testcases"
    md_path = tc_dir / "testcases.md"
    csv_path = tc_dir / "testcases.csv"
    uat_path = tc_dir / "uat_checklist.md"

    for p, label in [
        (md_path, "04_testcases/testcases.md"),
        (csv_path, "04_testcases/testcases.csv"),
        (uat_path, "04_testcases/uat_checklist.md"),
    ]:
        if not p.exists():
            errors.append(f"缺少交付物: {label}")
        else:
            txt = p.read_text(encoding="utf-8")
            if len(txt.strip()) < 100:
                errors.append(f"{label} 内容过短（<100 字符）。")
            check_placeholders(txt, label, errors, warnings)

    if not csv_path.exists():
        return

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            errors.append("04_testcases/testcases.csv 表头为空")
            return
        missing_cols = [c for c in TESTCASE_REQUIRED_COLUMNS if c not in reader.fieldnames]
        if missing_cols:
            errors.append(f"testcases.csv 缺少必填列: {', '.join(missing_cols)}")
            return
        rows = [
            {k: (v or "").strip() for k, v in r.items()}
            for r in reader
            if any((v or "").strip() for v in r.values())
        ]

    metrics["tc_count"] = len(rows)
    if not rows:
        errors.append("04_testcases/testcases.csv 没有任何测试用例数据行。")
        return

    tc_by_fr: Dict[str, List[str]] = {}
    csv_tc_ids: Set[str] = set()
    neg_keywords = (
        "异常", "逆向", "权限", "边界", "并发", "负向", "驳回", "反审核",
        "幻觉", "兜底", "超时", "限流", "越权",
        "exception", "negative", "rbac", "security", "fallback", "edge",
    )
    neg_count = 0

    for idx, row in enumerate(rows, start=2):
        tc_id = row.get("tc_id", "")
        fr_id = row.get("fr_id", "")
        if not re.match(r"^TC-\d+$", tc_id):
            errors.append(f"testcases.csv 第 {idx} 行 tc_id 格式非法: '{tc_id}'（应为 TC-001）")
        else:
            if tc_id in csv_tc_ids:
                errors.append(f"testcases.csv 存在重复 tc_id: {tc_id}")
            csv_tc_ids.add(tc_id)
        for fid in re.findall(r"FR-\d+", fr_id):
            tc_by_fr.setdefault(fid, []).append(tc_id)
        if not re.findall(r"FR-\d+", fr_id):
            errors.append(f"testcases.csv 第 {idx} 行 ({tc_id}) 未关联有效 FR-XXX")
        stype = (row.get("scenario_type", "") + " " + row.get("title", "")).lower()
        if any(k in stype for k in neg_keywords):
            neg_count += 1

    metrics["negative_tc_count"] = neg_count
    if neg_count == 0:
        if pack.get("require_negative_testcases", True):
            errors.append(
                f"testcases.csv 缺少异常/逆向/权限/边界类测试场景（pack={pack['pack_id']} 必测项）。"
            )
        else:
            warnings.append("建议补充至少 1 条异常或边界类测试用例。")

    rtm_rows = load_rtm(project_dir, errors)
    fr_rows = [r for r in rtm_rows if r.get("fr_id")]
    p0_uncovered = []
    p0_single_tc = []
    rtm_missing_tc_link = []

    for r in fr_rows:
        fid = r["fr_id"]
        is_p0 = r.get("priority", "").upper() == "P0"
        tcs_in_csv = tc_by_fr.get(fid, [])
        tcs_in_rtm = re.findall(r"TC-\d+", r.get("tc_ids", ""))
        if is_p0 and not tcs_in_csv:
            p0_uncovered.append(fid)
        elif is_p0 and len(tcs_in_csv) < 2:
            p0_single_tc.append(fid)
        if is_p0 and not tcs_in_rtm:
            rtm_missing_tc_link.append(fid)

    if p0_uncovered:
        errors.append(f"P0 需求缺少测试用例覆盖: {', '.join(sorted(set(p0_uncovered)))}")
    if rtm_missing_tc_link:
        errors.append(f"rtm.csv 中 P0 需求未回填 tc_ids: {', '.join(sorted(set(rtm_missing_tc_link)))}")
    if p0_single_tc:
        warnings.append(
            f"以下 P0 需求仅覆盖 1 条用例，建议补充正向+异常双覆盖: {', '.join(sorted(set(p0_single_tc)))}"
        )

    covered = sum(1 for r in fr_rows if re.findall(r"TC-\d+", r.get("tc_ids", "")))
    metrics["fr_to_tc_coverage"] = f"{covered}/{len(fr_rows)}" if fr_rows else "0/0"


def check_stage_05(
    project_dir: Path, state: dict, pack: dict, errors: List[str], warnings: List[str], metrics: dict
) -> None:
    app_dir = project_dir / "05_app"
    if not app_dir.exists():
        errors.append("缺少 05_app/ 目录")
        return

    readme_path = app_dir / "README.md"
    walkthrough_candidates = [app_dir / "WALKTHROUGH.md", app_dir / "walkthrough.md"]
    walkthrough_path = next((p for p in walkthrough_candidates if p.exists()), None)

    if not readme_path.exists():
        errors.append("缺少 05_app/README.md（需包含启动命令、测试命令与账号说明）")
    else:
        check_placeholders(readme_path.read_text(encoding="utf-8"), "05_app/README.md", errors, warnings)

    if not walkthrough_path:
        errors.append("缺少 05_app/WALKTHROUGH.md（交付走查与测试验证报告）")
    else:
        wt_text = walkthrough_path.read_text(encoding="utf-8")
        if len(wt_text.strip()) < 200:
            errors.append("05_app/WALKTHROUGH.md 内容过短，请补充实现与验证实证。")
        check_placeholders(wt_text, f"05_app/{walkthrough_path.name}", errors, warnings)

    ignored_dirs = {"node_modules", ".venv", "venv", "__pycache__", ".git", "dist", "build"}
    doc_names = {"readme.md", "walkthrough.md", "architecture.md"}
    code_files = []
    for p in app_dir.rglob("*"):
        if p.is_file() and not any(part in ignored_dirs for part in p.parts):
            if p.name.lower() not in doc_names and not p.name.startswith("."):
                code_files.append(p)
    metrics["app_code_files"] = len(code_files)
    if not code_files:
        errors.append("05_app/ 中未检测到源代码或测试文件。")

    rtm_rows = load_rtm(project_dir, errors)
    fr_rows = [r for r in rtm_rows if r.get("fr_id")]
    if not fr_rows and get_project_track(state) == "lite":
        warnings.append("Lite 模式 rtm.csv 中暂无 FR-XXX 登记，建议回填实现模块与验证状态。")
        metrics["fr_verified"] = "N/A(lite)"
        return

    p0_missing_code = []
    p0_unverified = []
    for r in fr_rows:
        if r.get("priority", "").upper() == "P0":
            if not r.get("code_module"):
                p0_missing_code.append(r["fr_id"])
            vstatus = r.get("verification_status", "").lower()
            if not vstatus or any(bad in vstatus for bad in ("fail", "unverified", "pending", "未验证", "失败")):
                if "manual-uat" not in vstatus:
                    p0_unverified.append(f"{r['fr_id']}({r.get('verification_status') or 'empty'})")
    if p0_missing_code:
        errors.append(f"rtm.csv 中 P0 需求未登记 code_module: {', '.join(sorted(set(p0_missing_code)))}")
    if p0_unverified:
        errors.append(f"rtm.csv 中 P0 需求尚未验证通过: {', '.join(sorted(set(p0_unverified)))}")

    verified = sum(
        1
        for r in fr_rows
        if r.get("verification_status")
        and "pass" in r.get("verification_status", "").lower()
    )
    metrics["fr_verified"] = f"{verified}/{len(fr_rows)}" if fr_rows else "0/0"


CHECKERS = {
    "00_intake": check_stage_00,
    "01_brd": check_stage_01,
    "02_prd": check_stage_02,
    "03_prototype": check_stage_03,
    "04_testcases": check_stage_04,
    "05_app": check_stage_05,
}


def run_stage_check(project_dir: Path, state: dict, pack: dict, stage: str) -> dict:
    errors: List[str] = []
    warnings: List[str] = []
    metrics: dict = {}
    CHECKERS[stage](project_dir, state, pack, errors, warnings, metrics)
    return {
        "stage": stage,
        "passed": len(errors) == 0,
        "checked_at": now_iso(),
        "errors": errors,
        "warnings": warnings,
        "metrics": metrics,
    }


def apply_decision(
    state: dict,
    stage: str,
    decision: str,
    comment: str,
    gate_result: Optional[dict],
    force_decision: bool,
) -> str:
    ts = now_iso()
    st_info = state["stages"][stage]
    cur_ver = st_info.get("version") or "v0.1"
    active_stages = get_active_stages(state)

    if decision == "approved":
        last_gate = gate_result or st_info.get("gate_check")
        if not force_decision and (not last_gate or not last_gate.get("passed")):
            sys.exit(
                f"[ERROR] Stage '{stage}' has not passed gate_check yet. "
                "Fix blocking errors first, or pass --force-decision to override."
            )
        frozen_ver = bump_version(cur_ver, freeze=True)
        st_info["version"] = frozen_ver
        st_info["status"] = "approved"
        st_info["approvals"].append(
            {
                "version": frozen_ver,
                "decision": "approved",
                "reviewer": state.get("owner", "PM"),
                "comment": comment or "Approved",
                "timestamp": ts,
            }
        )

        next_stage = get_next_active_stage(state, stage)
        target_stop = state.get("target_stop_stage", active_stages[-1])
        cur_idx = STAGE_ORDER.index(stage)
        target_idx = STAGE_ORDER.index(target_stop) if target_stop in STAGE_ORDER else len(STAGE_ORDER) - 1

        if next_stage is None:
            state["status"] = "completed"
            msg = (
                f"Stage {stage} ({frozen_ver}) APPROVED. Pipeline COMPLETED! "
                f"Run export_bundle.py --project {state['project_slug']} --up-to {stage}"
            )
        elif cur_idx >= target_idx:
            state["status"] = "parked"
            msg = (
                f"Stage {stage} ({frozen_ver}) APPROVED and reached target_stop_stage ({target_stop}). "
                f"Project PARKED. Run: python3 scripts/export_bundle.py --project {state['project_slug']} --up-to {stage}"
            )
        else:
            state["current_stage"] = next_stage
            state["status"] = "in_progress"
            next_info = state["stages"][next_stage]
            if next_info["status"] in ("pending", "skipped"):
                next_info["status"] = "in_progress"
            if not next_info.get("version"):
                next_info["version"] = "v0.1"
            msg = f"Stage {stage} ({frozen_ver}) APPROVED. Advanced current_stage -> {next_stage}."

        state["history"].append(
            {
                "timestamp": ts,
                "event": "stage_approved",
                "stage": stage,
                "detail": f"{frozen_ver}: {comment or 'Approved'}",
            }
        )
        state["updated_at"] = ts
        return msg

    if decision == "changes_requested":
        new_ver = bump_version(cur_ver, freeze=False)
        st_info["version"] = new_ver
        st_info["status"] = "in_progress"
        st_info["approvals"].append(
            {
                "version": cur_ver,
                "decision": "changes_requested",
                "reviewer": state.get("owner", "PM"),
                "comment": comment or "Changes requested",
                "timestamp": ts,
            }
        )
        state["current_stage"] = stage
        state["status"] = "in_progress"
        state["history"].append(
            {
                "timestamp": ts,
                "event": "changes_requested",
                "stage": stage,
                "detail": f"{cur_ver}->{new_ver}: {comment}",
            }
        )
        state["updated_at"] = ts
        return f"Stage {stage} marked changes_requested. Version bumped {cur_ver} -> {new_ver}."

    if decision == "parked":
        st_info["approvals"].append(
            {
                "version": cur_ver,
                "decision": "parked",
                "reviewer": state.get("owner", "PM"),
                "comment": comment or f"Parked at {stage}",
                "timestamp": ts,
            }
        )
        state["current_stage"] = stage
        state["target_stop_stage"] = stage
        state["status"] = "parked"
        state["history"].append(
            {
                "timestamp": ts,
                "event": "project_parked",
                "stage": stage,
                "detail": comment or f"Parked at {stage}",
            }
        )
        state["updated_at"] = ts
        return (
            f"Project PARKED at {stage} ({cur_ver}). "
            f"Run: python3 scripts/export_bundle.py --project {state['project_slug']} --up-to {stage}"
        )

    sys.exit(f"[ERROR] Unsupported decision: {decision}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run Stage-Gate quality checks and update state.json for a project (Harness v2.0)."
    )
    parser.add_argument("--project", required=True, help="Project slug under projects/")
    parser.add_argument(
        "--stage",
        default=None,
        help="Stage ID to check (00_intake..05_app, or 'all'). Defaults to current_stage in state.json.",
    )
    parser.add_argument(
        "--update-state",
        action="store_true",
        help="Write gate_check result into projects/<slug>/state.json",
    )
    parser.add_argument(
        "--record-decision",
        choices=["approved", "changes_requested", "parked"],
        default=None,
        help="Record PM review decision and advance/bump/park state.json",
    )
    parser.add_argument("--comment", default="", help="Review comment for --record-decision")
    parser.add_argument(
        "--force-decision",
        action="store_true",
        help="Allow recording approval even if gate_check has errors",
    )
    parser.add_argument(
        "--set-stop-at",
        choices=STAGE_ORDER,
        default=None,
        help="Update target_stop_stage in state.json (e.g., to resume a parked project)",
    )
    parser.add_argument(
        "--set-track",
        choices=list(TRACKS.keys()),
        default=None,
        help="Switch pipeline track (lite | standard | enterprise) and update active_stages",
    )
    parser.add_argument(
        "--rollback-to",
        choices=STAGE_ORDER,
        default=None,
        help="Rollback current_stage to an earlier stage for controlled revision",
    )
    parser.add_argument("--json", action="store_true", help="Output result as JSON")
    args = parser.parse_args()

    project_dir = PROJECTS_DIR / args.project
    state_path = project_dir / "state.json"

    if not state_path.exists():
        sys.exit(f"[ERROR] Project state not found: {state_path}")

    state = json.loads(state_path.read_text(encoding="utf-8"))
    pack = load_pack(get_project_pack_id(state))
    state_modified = False

    if args.set_track:
        old_track = get_project_track(state)
        new_active = list(TRACKS[args.set_track]["stages"])
        state["track"] = args.set_track
        state["active_stages"] = new_active
        for sid, sinfo in state["stages"].items():
            if sid in new_active and sinfo.get("status") == "skipped":
                sinfo["status"] = "pending"
            elif sid not in new_active and sinfo.get("status") == "pending":
                sinfo["status"] = "skipped"
        state["history"].append(
            {
                "timestamp": now_iso(),
                "event": "track_updated",
                "stage": state["current_stage"],
                "detail": f"track: {old_track} -> {args.set_track} ({', '.join(new_active)})",
            }
        )
        state["updated_at"] = now_iso()
        state_modified = True

    if args.set_stop_at:
        old_stop = state.get("target_stop_stage")
        state["target_stop_stage"] = args.set_stop_at
        if state.get("status") == "parked":
            cur_idx = STAGE_ORDER.index(state["current_stage"])
            new_idx = STAGE_ORDER.index(args.set_stop_at)
            if new_idx > cur_idx:
                if state["stages"][state["current_stage"]]["status"] == "approved":
                    next_stage = get_next_active_stage(state, state["current_stage"])
                    if next_stage:
                        state["current_stage"] = next_stage
                        if state["stages"][next_stage]["status"] in ("pending", "skipped"):
                            state["stages"][next_stage]["status"] = "in_progress"
                        if not state["stages"][next_stage].get("version"):
                            state["stages"][next_stage]["version"] = "v0.1"
                state["status"] = "in_progress"
        state["history"].append(
            {
                "timestamp": now_iso(),
                "event": "target_stop_updated",
                "stage": state["current_stage"],
                "detail": f"target_stop_stage: {old_stop} -> {args.set_stop_at}",
            }
        )
        state["updated_at"] = now_iso()
        state_modified = True

    if args.rollback_to:
        old_stage = state["current_stage"]
        state["current_stage"] = args.rollback_to
        state["status"] = "in_progress"
        st_info = state["stages"][args.rollback_to]
        st_info["status"] = "in_progress"
        st_info["version"] = bump_version(st_info.get("version"), freeze=False)
        state["history"].append(
            {
                "timestamp": now_iso(),
                "event": "stage_rollback",
                "stage": args.rollback_to,
                "detail": f"Rolled back from {old_stage} to {args.rollback_to}: {args.comment or 'Upstream revision'}",
            }
        )
        state["updated_at"] = now_iso()
        state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(
            f"[OK] Rolled back project '{args.project}' from {old_stage} -> {args.rollback_to} "
            f"(version now {st_info['version']}). Run scripts/impact.py to check downstream impact."
        )
        return

    target_stage = args.stage or state["current_stage"]
    active_stages = get_active_stages(state)

    if target_stage == "all":
        cur_idx = STAGE_ORDER.index(state["current_stage"])
        stages_to_check = [s for s in active_stages if STAGE_ORDER.index(s) <= cur_idx]
    else:
        if target_stage not in STAGE_ORDER:
            sys.exit(
                f"[ERROR] Invalid stage '{target_stage}'. Choose from: {', '.join(STAGE_ORDER)} or 'all'"
            )
        stages_to_check = [target_stage]

    results = [run_stage_check(project_dir, state, pack, st) for st in stages_to_check]
    all_passed = all(r["passed"] for r in results)

    if args.update_state:
        for r in results:
            st = r["stage"]
            st_info = state["stages"][st]
            st_info["gate_check"] = r
            if not st_info.get("version"):
                st_info["version"] = "v0.1"
            if st_info["status"] != "approved":
                st_info["status"] = "awaiting_approval" if r["passed"] else "gate_failed"
        if len(results) == 1 and results[0]["stage"] == state["current_stage"]:
            state["status"] = "awaiting_review" if results[0]["passed"] else "in_progress"
        state["updated_at"] = now_iso()
        state_modified = True

    decision_msg = None
    if args.record_decision:
        if target_stage == "all":
            sys.exit("[ERROR] --record-decision requires a single --stage, not 'all'.")
        gate_res = results[0]
        state["stages"][target_stage]["gate_check"] = gate_res
        decision_msg = apply_decision(
            state,
            target_stage,
            args.record_decision,
            args.comment,
            gate_res,
            args.force_decision,
        )
        state_modified = True

    if state_modified:
        state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    pack_id = get_project_pack_id(state)
    track = get_project_track(state)

    if args.json:
        print(
            json.dumps(
                {
                    "project": args.project,
                    "pack": pack_id,
                    "track": track,
                    "passed": all_passed,
                    "results": results,
                    "decision_message": decision_msg,
                    "current_stage": state["current_stage"],
                    "status": state["status"],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print("=" * 72)
        print(f"HARNESS GATE CHECK v2.0 | Project: {state['project_name']} ({args.project})")
        print(
            f"Pack: {pack_id} | Domain: {state['domain']} | Track: {track} | "
            f"Current: {state['current_stage']} | Stop: {state['target_stop_stage']} | Status: {state['status']}"
        )
        print("=" * 72)
        for r in results:
            ver = state["stages"][r["stage"]].get("version") or "-"
            badge = "PASS" if r["passed"] else "FAIL"
            print(f"\n[{badge}] Stage: {r['stage']} ({ver})")
            if r["metrics"]:
                m_str = ", ".join(f"{k}={v}" for k, v in r["metrics"].items())
                print(f"  Metrics:  {m_str}")
            if r["errors"]:
                print(f"  Errors ({len(r['errors'])} blocking):")
                for e in r["errors"]:
                    print(f"    - [X] {e}")
            else:
                print("  Errors:   0")
            if r["warnings"]:
                print(f"  Warnings ({len(r['warnings'])} advisory):")
                for w in r["warnings"]:
                    print(f"    - [!] {w}")
        if decision_msg:
            print(f"\n[STATE] {decision_msg}")
        print("=" * 72)

    if not all_passed and not (args.record_decision and args.force_decision):
        sys.exit(1)


if __name__ == "__main__":
    main()
