#!/usr/bin/env python3
"""RTM-based Change Impact Analyzer & Change Request (CR) generator for Harness v2.0."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Set

from harness_core import PROJECTS_DIR, load_rtm_rows, now_iso, today_str

IGNORED_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "exports"}
SCAN_EXTS = {".md", ".csv", ".html", ".js", ".ts", ".tsx", ".jsx", ".css", ".py", ".json", ".sql"}


def find_impacted_rows(
    rtm_rows: List[Dict[str, str]], target_ids: Set[str], keyword: str | None
) -> List[Dict[str, str]]:
    matched = []
    kw = (keyword or "").strip().lower()
    for r in rtm_rows:
        row_blob = " ".join(r.values())
        row_ids = set(re.findall(r"\b(?:PAIN|BR|FR|UI|TC)-\d+\b", row_blob))
        id_hit = bool(target_ids and (row_ids & target_ids))
        kw_hit = bool(kw and kw in row_blob.lower())
        if id_hit or kw_hit:
            matched.append(r)
    return matched


def scan_file_references(project_dir: Path, lookup_tokens: Set[str]) -> Dict[str, List[str]]:
    """Scan docs, prototype, testcases, and 05_app files for exact mentions of impacted IDs."""
    refs: Dict[str, List[str]] = {}
    if not lookup_tokens:
        return refs
    pattern = re.compile(r"\b(" + "|".join(re.escape(t) for t in sorted(lookup_tokens)) + r")\b")
    for p in sorted(project_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(project_dir)
        if any(part in IGNORED_DIRS for part in rel.parts):
            continue
        if rel.parts[0] == "changes" or p.name == "state.json":
            continue
        if p.suffix.lower() not in SCAN_EXTS:
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        hits = sorted(set(pattern.findall(text)))
        if hits:
            refs[str(rel)] = hits
    return refs


def next_cr_id(changes_dir: Path) -> str:
    if not changes_dir.exists():
        return "CR-001"
    nums = []
    for p in changes_dir.glob("CR-*.md"):
        m = re.match(r"^CR-(\d+)", p.name)
        if m:
            nums.append(int(m.group(1)))
    return f"CR-{(max(nums) + 1) if nums else 1:03d}"


def slugify_title(title: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9\u4e00-\u9fff]+", "-", title).strip("-").lower()
    return s[:40] or "change"


def render_cr_markdown(
    cr_id: str,
    title: str,
    state: dict,
    target_ids: List[str],
    keyword: str | None,
    impacted_rows: List[Dict[str, str]],
    summary: dict,
    file_refs: Dict[str, List[str]],
) -> str:
    lines = [
        f"# 变更请求与影响分析单（{cr_id}）— {title}",
        "",
        f"> **所属项目**：{state['project_name']} (`{state['project_slug']}`)  ",
        f"> **发起日期**：{today_str()}  ",
        f"> **变更目标**：IDs=`{', '.join(target_ids) or '-'}` | Keyword=`{keyword or '-'}`  ",
        f"> **当前项目阶段**：`{state['current_stage']}`（状态：`{state['status']}`）  ",
        f"> **CR 状态**：`OPEN`（待评审执行）",
        "",
        "---",
        "",
        "## 1. 变更说明与动机",
        f"- **变更标题**：{title}",
        "- **业务原因与目标**：[待确认] 请补充本次需求变更的触发背景与验收标准。",
        "",
        "## 2. 自动化影响面汇总（基于 `rtm.csv`）",
        f"- **关联痛点（PAIN）**：{', '.join(summary['pains']) or '-'}",
        f"- **关联商业需求（BR）**：{', '.join(summary['brs']) or '-'}",
        f"- **受影响功能需求（FR）**：{', '.join(summary['frs']) or '-'}（共 {len(summary['frs'])} 项）",
        f"- **受影响原型视图（UI）**：{', '.join(summary['uis']) or '-'}",
        f"- **需回归测试用例（TC）**：{', '.join(summary['tcs']) or '-'}",
        f"- **受影响代码模块**：{', '.join(summary['code_modules']) or '-'}",
        "",
        "### 受影响 RTM 明细",
        "| PAIN | BR | FR | 优先级 | 功能标题 | UI | TC | 代码模块 |",
        "| :--- | :--- | :--- | :---: | :--- | :--- | :--- | :--- |",
    ]
    for r in impacted_rows:
        lines.append(
            f"| `{r.get('pain_id') or '-'}` | `{r.get('br_id') or '-'}` | `{r.get('fr_id') or '-'}` | "
            f"{r.get('priority') or '-'} | {r.get('fr_title') or '-'} | `{r.get('ui_id') or '-'}` | "
            f"`{r.get('tc_ids') or '-'}` | `{r.get('code_module') or '-'}` |"
        )
    if not impacted_rows:
        lines.append("| - | - | - | - | （未在 rtm.csv 中命中，可能为新增功能） | - | - | - |")

    lines += [
        "",
        "## 3. 涉及文件同步清单（源码与文档扫描结果）",
    ]
    if file_refs:
        for rel_path, hits in file_refs.items():
            lines.append(f"- [ ] `{rel_path}` — 命中标识：`{', '.join(hits)}`")
    else:
        lines.append("- [ ] （未扫描到已有引用文件，请按新增需求同步上游文档与 `rtm.csv`）")

    lines += [
        "",
        "## 4. 受控变更执行检查表",
        "- [ ] 上游文档（`01_brd.md` / `02_prd.md`）已修订并递增版本号",
        "- [ ] `rtm.csv` 已同步新增/修改条目",
        "- [ ] 原型（`03_prototype/`）与测试用例（`04_testcases/`）已同步更新",
        "- [ ] 代码（`05_app/`）与自动化回归测试已通过",
        f"- [ ] 已重新执行 `python3 scripts/gate_check.py --project {state['project_slug']} --stage all`",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Analyze upstream/downstream change impact via RTM & file scan, or create a Change Request (CR)."
    )
    parser.add_argument("--project", required=True, help="Project slug under projects/")
    parser.add_argument("--ids", nargs="*", default=[], help="Requirement IDs to analyze (e.g. BR-01 FR-003 UI-002)")
    parser.add_argument("--keyword", default=None, help="Optional keyword filter across rtm.csv")
    parser.add_argument("--create-cr", default=None, help="Create a Change Request markdown file with this title")
    parser.add_argument("--list-crs", action="store_true", help="List existing CR files for this project")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args()

    project_dir = PROJECTS_DIR / args.project
    state_path = project_dir / "state.json"
    if not state_path.exists():
        sys.exit(f"[ERROR] Project state not found: {state_path}")

    state = json.loads(state_path.read_text(encoding="utf-8"))
    changes_dir = project_dir / "changes"

    if args.list_crs:
        crs = sorted(changes_dir.glob("CR-*.md")) if changes_dir.exists() else []
        print(f"=== Change Requests for '{args.project}' ({len(crs)}) ===")
        for p in crs:
            print(f"  - {p.relative_to(project_dir)}")
        return

    if not args.ids and not args.keyword:
        parser.error("Provide --ids (e.g. --ids FR-001) and/or --keyword (or use --list-crs).")

    target_ids = {i.upper().strip() for i in args.ids if i.strip()}
    rtm_rows = load_rtm_rows(project_dir / "rtm.csv")
    impacted = find_impacted_rows(rtm_rows, target_ids, args.keyword)

    pains = sorted({pid for r in impacted for pid in re.findall(r"PAIN-\d+", r.get("pain_id", ""))})
    brs = sorted({bid for r in impacted for bid in re.findall(r"BR-\d+", r.get("br_id", ""))})
    frs = sorted({fid for r in impacted for fid in re.findall(r"FR-\d+", r.get("fr_id", ""))})
    uis = sorted({uid for r in impacted for uid in re.findall(r"UI-\d+", r.get("ui_id", ""))})
    tcs = sorted({tid for r in impacted for tid in re.findall(r"TC-\d+", r.get("tc_ids", ""))})
    code_modules = sorted({r["code_module"] for r in impacted if r.get("code_module")})

    lookup_tokens = set(target_ids) | set(brs) | set(frs) | set(uis) | set(tcs)
    file_refs = scan_file_references(project_dir, lookup_tokens)

    summary = {
        "pains": pains,
        "brs": brs,
        "frs": frs,
        "uis": uis,
        "tcs": tcs,
        "code_modules": code_modules,
    }

    cr_path_str = None
    if args.create_cr:
        changes_dir.mkdir(parents=True, exist_ok=True)
        cr_id = next_cr_id(changes_dir)
        cr_file = changes_dir / f"{cr_id}_{slugify_title(args.create_cr)}.md"
        cr_md = render_cr_markdown(
            cr_id,
            args.create_cr,
            state,
            sorted(target_ids),
            args.keyword,
            impacted,
            summary,
            file_refs,
        )
        cr_file.write_text(cr_md, encoding="utf-8")
        cr_path_str = str(cr_file)

        ts = now_iso()
        state.setdefault("changes", []).append(
            {
                "cr_id": cr_id,
                "title": args.create_cr,
                "status": "open",
                "target_ids": sorted(target_ids),
                "impacted_frs": frs,
                "file": str(cr_file.relative_to(project_dir)),
                "created_at": ts,
            }
        )
        state["history"].append(
            {
                "timestamp": ts,
                "event": "change_request_created",
                "stage": state["current_stage"],
                "detail": f"{cr_id}: {args.create_cr} (impacted FRs: {', '.join(frs) or 'none'})",
            }
        )
        state["updated_at"] = ts
        state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    payload = {
        "project": args.project,
        "query": {"ids": sorted(target_ids), "keyword": args.keyword},
        "impacted_row_count": len(impacted),
        "summary": summary,
        "file_references": file_refs,
        "created_cr": cr_path_str,
    }

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return

    print("=" * 76)
    print(f"CHANGE IMPACT ANALYSIS | Project: {state['project_name']} ({args.project})")
    print(f"Query IDs: {', '.join(sorted(target_ids)) or '-'} | Keyword: {args.keyword or '-'}")
    print("=" * 76)
    print(f"  Impacted RTM Rows:   {len(impacted)}")
    print(f"  PAINs:               {', '.join(pains) or '-'}")
    print(f"  BRs:                 {', '.join(brs) or '-'}")
    print(f"  FRs ({len(frs)}):              {', '.join(frs) or '-'}")
    print(f"  UIs ({len(uis)}):              {', '.join(uis) or '-'}")
    print(f"  TCs ({len(tcs)}):              {', '.join(tcs) or '-'}")
    print(f"  Code Modules ({len(code_modules)}):     {', '.join(code_modules) or '-'}")
    print(f"\n  Files referencing impacted IDs ({len(file_refs)}):")
    for rel_path, hits in file_refs.items():
        print(f"    - {rel_path:<45} [{', '.join(hits[:8])}{'...' if len(hits) > 8 else ''}]")
    if cr_path_str:
        print(f"\n[OK] Change Request generated: {cr_path_str}")
    print("=" * 76)


if __name__ == "__main__":
    main()
