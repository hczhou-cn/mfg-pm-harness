#!/usr/bin/env python3
"""Shared core definitions, Domain Pack loader, Track definitions, and RTM helpers for Harness v2.0."""

from __future__ import annotations

import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
PACKS_DIR = ROOT_DIR / "packs"
STACKS_DIR = ROOT_DIR / "stacks"
TEMPLATES_DIR = ROOT_DIR / "templates"
PROJECTS_DIR = ROOT_DIR / "projects"

ALL_STAGES: List[Tuple[str, str, List[str], List[str]]] = [
    # (stage_id, label, state_artifacts, export_paths)
    ("00_intake", "需求采集与痛点结构化", ["00_intake.md"], ["00_intake.md"]),
    ("01_brd", "商业需求文档 (BRD)", ["01_brd.md", "rtm.csv"], ["01_brd.md"]),
    ("02_prd", "产品需求文档 (PRD)", ["02_prd.md", "rtm.csv"], ["02_prd.md"]),
    (
        "03_prototype",
        "高保真交互原型",
        ["03_prototype/index.html", "03_prototype/README.md"],
        ["03_prototype"],
    ),
    (
        "04_testcases",
        "测试用例与 UAT 验收清单",
        [
            "04_testcases/testcases.md",
            "04_testcases/testcases.csv",
            "04_testcases/uat_checklist.md",
        ],
        ["04_testcases"],
    ),
    (
        "05_app",
        "全栈软件实现与交付",
        ["05_app/README.md", "05_app/WALKTHROUGH.md"],
        ["05_app"],
    ),
]

STAGE_IDS: List[str] = [s[0] for s in ALL_STAGES]
STAGE_META: Dict[str, dict] = {
    s[0]: {"id": s[0], "label": s[1], "artifacts": s[2], "export_paths": s[3]}
    for s in ALL_STAGES
}

TRACKS: Dict[str, dict] = {
    "lite": {
        "name": "极速 MVP / 轻量模式",
        "description": "适合一人公司独立产品、内部小工具或快速原型验证，跳过重型 BRD 与独立测试文档",
        "stages": ["00_intake", "03_prototype", "05_app"],
    },
    "standard": {
        "name": "标准商业 / 售前交付模式",
        "description": "适合常规 B 端/SaaS 研发、外包移交或客户售前演示，聚焦需求→PRD→原型→交付",
        "stages": ["00_intake", "02_prd", "03_prototype", "05_app"],
    },
    "enterprise": {
        "name": "企业级强合规全流程模式",
        "description": "适合制造业/主机厂/招投标等强合规复杂项目，完整执行 6 阶段与 UAT 验收闭环",
        "stages": [
            "00_intake",
            "01_brd",
            "02_prd",
            "03_prototype",
            "04_testcases",
            "05_app",
        ],
    },
}

DEFAULT_STACKS = ["python-sqlite", "fastapi-react", "nextjs-supabase", "custom"]

RTM_REQUIRED_COLUMNS = [
    "pain_id",
    "br_id",
    "fr_id",
    "priority",
    "fr_title",
    "ui_id",
    "tc_ids",
    "code_module",
    "verification_status",
    "notes",
]

DEFAULT_STAGE_REQUIRED_HEADINGS: Dict[str, List[List[str]]] = {
    "00_intake": [
        ["背景", "场景"],
        ["组织", "角色", "用户"],
        ["痛点", "问题"],
        ["目标", "范围", "边界"],
        ["约束", "集成", "依赖"],
        ["假设", "待确认"],
    ],
    "01_brd": [
        ["摘要", "背景", "愿景"],
        ["痛点", "现状"],
        ["商业目标", "指标", "KPI", "ROI"],
        ["范围", "边界"],
        ["干系人", "组织", "角色"],
        ["合规", "安全", "风险"],
        ["里程碑", "上线", "规划"],
    ],
    "02_prd": [
        ["概述", "定位", "总览"],
        ["角色", "权限", "RBAC", "用户"],
        ["流程", "状态机", "交互"],
        ["功能需求"],
        ["字段", "数据模型", "实体"],
        ["异常", "逆向", "边界", "兜底"],
        ["接口", "集成", "API"],
        ["非功能", "性能", "安全", "审计"],
    ],
}

DEFAULT_ESTIMATION_PROFILE = {
    "P0": {"design": 0.5, "dev": 2.0, "qa": 0.5},
    "P1": {"design": 0.5, "dev": 1.5, "qa": 0.5},
    "P2": {"design": 0.25, "dev": 1.0, "qa": 0.25},
}


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def list_packs() -> List[str]:
    if not PACKS_DIR.exists():
        return ["mfg-b2b"]
    packs = sorted(
        p.name for p in PACKS_DIR.iterdir() if p.is_dir() and (p / "pack.json").exists()
    )
    return packs or ["mfg-b2b"]


def load_pack(pack_id: Optional[str]) -> Dict[str, Any]:
    """Load a domain pack manifest; gracefully falls back to mfg-b2b / defaults for v1.0 compatibility."""
    pid = pack_id or "mfg-b2b"
    pack_file = PACKS_DIR / pid / "pack.json"
    if pack_file.exists():
        data = json.loads(pack_file.read_text(encoding="utf-8"))
        data.setdefault("pack_id", pid)
        data.setdefault("principles_file", f"packs/{pid}/principles.md")
        data.setdefault("stage_required_headings", DEFAULT_STAGE_REQUIRED_HEADINGS)
        data.setdefault("estimation_profile", DEFAULT_ESTIMATION_PROFILE)
        data.setdefault("require_negative_testcases", True)
        data.setdefault("require_mermaid_in_prd", True)
        data.setdefault("default_track", "standard")
        data.setdefault("default_stack", "python-sqlite")
        return data
    return {
        "pack_id": pid,
        "name": pid,
        "description": "Default fallback domain pack",
        "default_domain": "General",
        "valid_domains": ["General"],
        "default_track": "enterprise",
        "default_stack": "python-sqlite",
        "principles_file": f"packs/{pid}/principles.md",
        "stage_required_headings": DEFAULT_STAGE_REQUIRED_HEADINGS,
        "estimation_profile": DEFAULT_ESTIMATION_PROFILE,
        "require_negative_testcases": True,
        "require_mermaid_in_prd": True,
    }


def list_stacks() -> List[str]:
    if not STACKS_DIR.exists():
        return DEFAULT_STACKS
    found = sorted(p.stem for p in STACKS_DIR.glob("*.md"))
    if "custom" not in found:
        found.append("custom")
    return found or DEFAULT_STACKS


def get_project_pack_id(state: dict) -> str:
    return state.get("pack") or "mfg-b2b"


def get_project_track(state: dict) -> str:
    return state.get("track") or "enterprise"


def get_active_stages(state: dict) -> List[str]:
    """Return ordered active stage IDs for a project (backward-compatible with v1.0 state.json)."""
    active = state.get("active_stages")
    if isinstance(active, list) and active:
        return [s for s in STAGE_IDS if s in active]
    track = get_project_track(state)
    if track in TRACKS:
        return list(TRACKS[track]["stages"])
    return list(STAGE_IDS)


def get_next_active_stage(state: dict, stage: str) -> Optional[str]:
    active = get_active_stages(state)
    if stage in active:
        idx = active.index(stage)
        return active[idx + 1] if idx + 1 < len(active) else None
    # Fallback by global order
    cur_global = STAGE_IDS.index(stage)
    for s in active:
        if STAGE_IDS.index(s) > cur_global:
            return s
    return None


def resolve_stop_stage(track: str, requested_stop: Optional[str]) -> str:
    active = TRACKS[track]["stages"]
    if not requested_stop:
        return active[-1]
    if requested_stop in active:
        return requested_stop
    # Snap to nearest active stage <= requested_stop, or first active stage
    req_idx = STAGE_IDS.index(requested_stop)
    candidates = [s for s in active if STAGE_IDS.index(s) <= req_idx]
    return candidates[-1] if candidates else active[0]


def load_rtm_rows(rtm_path: Path) -> List[Dict[str, str]]:
    if not rtm_path.exists():
        return []
    with rtm_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            return []
        return [
            {k: (v or "").strip() for k, v in row.items() if k is not None}
            for row in reader
            if any((v or "").strip() for v in row.values())
        ]


def save_rtm_rows(rtm_path: Path, rows: List[Dict[str, str]]) -> None:
    rtm_path.parent.mkdir(parents=True, exist_ok=True)
    with rtm_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=RTM_REQUIRED_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({col: row.get(col, "") for col in RTM_REQUIRED_COLUMNS})


def compute_rtm_stats(rtm_rows: List[Dict[str, str]]) -> dict:
    pains = {
        pid
        for r in rtm_rows
        for pid in re.findall(r"PAIN-\d+", r.get("pain_id", ""))
    }
    brs = {
        bid
        for r in rtm_rows
        for bid in re.findall(r"BR-\d+", r.get("br_id", ""))
    }
    fr_rows = [r for r in rtm_rows if r.get("fr_id")]
    p0_rows = [r for r in fr_rows if r.get("priority", "").upper() == "P0"]
    ui_cov = sum(1 for r in fr_rows if r.get("ui_id"))
    tc_cov = sum(1 for r in fr_rows if r.get("tc_ids"))
    code_cov = sum(1 for r in fr_rows if r.get("code_module"))
    ver_cov = sum(
        1 for r in fr_rows if "pass" in (r.get("verification_status") or "").lower()
    )
    return {
        "pain_count": len(pains),
        "br_count": len(brs),
        "fr_count": len(fr_rows),
        "p0_count": len(p0_rows),
        "ui_covered": ui_cov,
        "tc_covered": tc_cov,
        "code_covered": code_cov,
        "verified": ver_cov,
    }


def extract_ids(text: str, prefix: str) -> Set[str]:
    return set(re.findall(rf"\b{prefix}-\d+\b", text))
