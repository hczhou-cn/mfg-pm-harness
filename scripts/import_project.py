#!/usr/bin/env python3
"""Import an existing document (PRD/BRD/Intake/CSV) or codebase mid-pipeline and auto-seed state.json & rtm.csv."""

from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Dict, List

from harness_core import (
    ALL_STAGES,
    PROJECTS_DIR,
    STAGE_IDS,
    TRACKS,
    list_packs,
    list_stacks,
    load_pack,
    now_iso,
    resolve_stop_stage,
    save_rtm_rows,
)


def validate_slug(slug: str) -> None:
    if not re.match(r"^[a-z0-9][a-z0-9_-]{1,63}$", slug):
        sys.exit(f"[ERROR] Invalid --slug '{slug}'. Use lowercase kebab-case (2-64 chars).")


def parse_markdown_to_rtm(text: str) -> List[Dict[str, str]]:
    """Extract PAIN/BR/FR/UI/TC IDs and titles from existing Markdown/text to bootstrap rtm.csv."""
    rows: List[Dict[str, str]] = []
    seen_frs: set[str] = set()
    seen_brs: set[str] = set()

    # 1. Look for explicit FR-XXX lines
    fr_pattern = re.compile(r"\b(FR-\d+)\b[^\n]*")
    for line in text.splitlines():
        m = fr_pattern.search(line)
        if not m:
            continue
        fr_id = m.group(1)
        if fr_id in seen_frs:
            continue
        seen_frs.add(fr_id)
        pains = re.findall(r"\bPAIN-\d+\b", line)
        brs = re.findall(r"\bBR-\d+\b", line)
        uis = re.findall(r"\bUI-\d+\b", line)
        tcs = re.findall(r"\bTC-\d+\b", line)
        prio_m = re.search(r"\b(P[012])\b", line)
        priority = prio_m.group(1) if prio_m else "P0"

        # Clean title
        clean_title = re.sub(r"[|`*#]+", " ", line)
        clean_title = re.sub(r"\b(?:PAIN|BR|FR|UI|TC)-\d+\b", "", clean_title)
        clean_title = re.sub(r"\bP[012]\b", "", clean_title)
        clean_title = re.sub(r"^[\s\-:：.]+", "", clean_title).strip()
        clean_title = clean_title[:80] or f"导入功能 {fr_id}"

        rows.append(
            {
                "pain_id": ",".join(dict.fromkeys(pains)),
                "br_id": ",".join(dict.fromkeys(brs)),
                "fr_id": fr_id,
                "priority": priority,
                "fr_title": clean_title,
                "ui_id": ",".join(dict.fromkeys(uis)),
                "tc_ids": ",".join(dict.fromkeys(tcs)),
                "code_module": "",
                "verification_status": "Imported-Pending",
                "notes": "Auto-extracted by import_project.py",
            }
        )

    # 2. If no FR found, look for BR-XX
    if not rows:
        for line in text.splitlines():
            for br_id in re.findall(r"\bBR-\d+\b", line):
                if br_id in seen_brs:
                    continue
                seen_brs.add(br_id)
                pains = re.findall(r"\bPAIN-\d+\b", line)
                clean = re.sub(r"[|`*#]+", " ", line).strip()[:80]
                rows.append(
                    {
                        "pain_id": ",".join(dict.fromkeys(pains)),
                        "br_id": br_id,
                        "fr_id": "",
                        "priority": "P0",
                        "fr_title": clean,
                        "ui_id": "",
                        "tc_ids": "",
                        "code_module": "",
                        "verification_status": "",
                        "notes": "Auto-extracted BR from imported doc",
                    }
                )

    # 3. If neither FR nor BR found, extract top H2/H3 feature headings as draft FRs
    if not rows:
        idx = 1
        for line in text.splitlines():
            hm = re.match(r"^#{2,3}\s+(.+)$", line.strip())
            if hm:
                title = hm.group(1).strip()
                if any(skip in title for skip in ("目录", "修订", "版本", "附录", "概述")):
                    continue
                rows.append(
                    {
                        "pain_id": f"PAIN-{idx:02d}",
                        "br_id": "",
                        "fr_id": f"FR-{idx:03d}",
                        "priority": "P0" if idx <= 5 else "P1",
                        "fr_title": title[:80],
                        "ui_id": "",
                        "tc_ids": "",
                        "code_module": "",
                        "verification_status": "Imported-Draft",
                        "notes": "Inferred from imported heading; review and refine",
                    }
                )
                idx += 1
                if idx > 20:
                    break

    return rows


def parse_csv_to_rtm(csv_path: Path) -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for i, r in enumerate(reader, start=1):
            norm = {k.strip().lower(): (v or "").strip() for k, v in r.items() if k}
            fr_id = norm.get("fr_id") or norm.get("id") or f"FR-{i:03d}"
            title = (
                norm.get("fr_title")
                or norm.get("title")
                or norm.get("name")
                or norm.get("需求名称")
                or norm.get("功能")
                or f"导入需求 {i}"
            )
            prio = (norm.get("priority") or norm.get("优先级") or "P0").upper()
            if prio not in ("P0", "P1", "P2"):
                prio = "P0"
            rows.append(
                {
                    "pain_id": norm.get("pain_id", ""),
                    "br_id": norm.get("br_id", ""),
                    "fr_id": fr_id,
                    "priority": prio,
                    "fr_title": title,
                    "ui_id": norm.get("ui_id", ""),
                    "tc_ids": norm.get("tc_ids", ""),
                    "code_module": norm.get("code_module", ""),
                    "verification_status": norm.get("verification_status", "Imported-Pending"),
                    "notes": norm.get("notes", "Imported from CSV"),
                }
            )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Import existing doc/CSV/codebase mid-pipeline to start a project without redoing earlier stages."
    )
    parser.add_argument("--slug", required=True, help="Target project slug (kebab-case)")
    parser.add_argument("--name", required=True, help="Human-readable project name")
    parser.add_argument("--pack", default="b2b-saas", choices=list_packs(), help="Domain pack (default: b2b-saas)")
    parser.add_argument("--track", default=None, choices=list(TRACKS.keys()), help="Pipeline track")
    parser.add_argument("--domain", default=None, help="Business domain tag")
    parser.add_argument("--stack", default=None, choices=list_stacks(), help="05_app stack preset")
    parser.add_argument("--owner", default="PM", help="Owner name")
    parser.add_argument("--from-file", default=None, help="Path to existing Markdown/text/CSV requirement file")
    parser.add_argument(
        "--as-stage",
        default="02_prd",
        choices=["00_intake", "01_brd", "02_prd"],
        help="Which stage the imported --from-file represents (default: 02_prd)",
    )
    parser.add_argument("--from-code", default=None, help="Path to existing source code folder to import into 05_app/")
    parser.add_argument(
        "--start-at",
        default=None,
        choices=STAGE_IDS,
        help="Active stage to start working on immediately (defaults to next stage after --as-stage, or 05_app for --from-code)",
    )
    parser.add_argument("--stop-at", default=None, choices=STAGE_IDS, help="Target stop stage")
    parser.add_argument("--force", action="store_true", help="Overwrite if project directory already exists")
    args = parser.parse_args()

    if not args.from_file and not args.from_code:
        parser.error("Provide at least one of --from-file or --from-code.")

    validate_slug(args.slug)
    pack = load_pack(args.pack)
    track = args.track or pack.get("default_track", "standard")
    active_stages = list(TRACKS[track]["stages"])
    domain = args.domain or pack.get("default_domain", "General")
    stack = args.stack or pack.get("default_stack", "python-sqlite")

    project_dir = PROJECTS_DIR / args.slug
    if project_dir.exists() and not args.force:
        sys.exit(f"[ERROR] Project directory already exists: {project_dir}. Use --force to overwrite.")

    for sub in ["03_prototype", "04_testcases", "05_app", "exports", "changes"]:
        (project_dir / sub).mkdir(parents=True, exist_ok=True)

    rtm_rows: List[Dict[str, str]] = []
    imported_sources: List[str] = []
    completed_imported_stage = None

    if args.from_file:
        src_file = Path(args.from_file).expanduser().resolve()
        if not src_file.exists():
            sys.exit(f"[ERROR] Source file not found: {src_file}")
        imported_sources.append(str(src_file))
        if src_file.suffix.lower() == ".csv":
            rtm_rows = parse_csv_to_rtm(src_file)
            shutil.copy2(src_file, project_dir / "imported_requirements.csv")
        else:
            raw_text = src_file.read_text(encoding="utf-8")
            stage_file_map = {
                "00_intake": "00_intake.md",
                "01_brd": "01_brd.md",
                "02_prd": "02_prd.md",
            }
            dest_name = stage_file_map[args.as_stage]
            (project_dir / dest_name).write_text(raw_text, encoding="utf-8")
            rtm_rows = parse_markdown_to_rtm(raw_text)
            completed_imported_stage = args.as_stage
            if args.as_stage not in active_stages:
                active_stages = sorted(set(active_stages) | {args.as_stage}, key=STAGE_IDS.index)

    if args.from_code:
        src_code = Path(args.from_code).expanduser().resolve()
        if not src_code.exists() or not src_code.is_dir():
            sys.exit(f"[ERROR] Source code directory not found: {src_code}")
        imported_sources.append(str(src_code))
        dest_app = project_dir / "05_app"
        ignored = shutil.ignore_patterns(".git", "node_modules", "__pycache__", ".venv", "venv", ".DS_Store")
        for item in src_code.iterdir():
            if item.name in {".git", "node_modules", "__pycache__", ".venv", "venv", ".DS_Store"}:
                continue
            target = dest_app / item.name
            if item.is_dir():
                if target.exists():
                    shutil.rmtree(target)
                shutil.copytree(item, target, ignore=ignored)
            else:
                shutil.copy2(item, target)

    # Determine start_stage
    if args.start_at:
        start_stage = args.start_at
    elif args.from_code and not args.from_file:
        start_stage = "05_app"
    elif completed_imported_stage:
        # Advance to next active stage after imported stage if available, else keep imported stage
        imp_idx = STAGE_IDS.index(completed_imported_stage)
        later = [s for s in active_stages if STAGE_IDS.index(s) > imp_idx]
        start_stage = later[0] if later else completed_imported_stage
    else:
        start_stage = active_stages[0]

    if start_stage not in active_stages:
        active_stages = sorted(set(active_stages) | {start_stage}, key=STAGE_IDS.index)

    stop_at = resolve_stop_stage(track, args.stop_at)
    if STAGE_IDS.index(stop_at) < STAGE_IDS.index(start_stage):
        stop_at = active_stages[-1]

    save_rtm_rows(project_dir / "rtm.csv", rtm_rows)

    ts = now_iso()
    start_idx = STAGE_IDS.index(start_stage)
    stages_state = {}
    for stage_id, label, artifacts, _ in ALL_STAGES:
        s_idx = STAGE_IDS.index(stage_id)
        if stage_id == completed_imported_stage and s_idx < start_idx:
            st_status = "approved"
            st_ver = "v1.0"
            approvals = [
                {
                    "version": "v1.0",
                    "decision": "approved",
                    "reviewer": args.owner,
                    "comment": f"Imported baseline from {Path(args.from_file).name}",
                    "timestamp": ts,
                }
            ]
        elif stage_id not in active_stages or s_idx < start_idx:
            st_status = "skipped"
            st_ver = None
            approvals = []
        elif stage_id == start_stage:
            st_status = "in_progress"
            st_ver = "v0.1"
            approvals = []
        else:
            st_status = "pending"
            st_ver = None
            approvals = []

        stages_state[stage_id] = {
            "label": label,
            "status": st_status,
            "version": st_ver,
            "artifacts": artifacts,
            "gate_check": None,
            "approvals": approvals,
        }

    state = {
        "schema_version": "2.0",
        "project_slug": args.slug,
        "project_name": args.name,
        "pack": args.pack,
        "track": track,
        "active_stages": active_stages,
        "domain": domain,
        "stack": stack,
        "owner": args.owner,
        "created_at": ts,
        "updated_at": ts,
        "current_stage": start_stage,
        "target_stop_stage": stop_at,
        "status": "in_progress",
        "imported_from": imported_sources,
        "stages": stages_state,
        "changes": [],
        "history": [
            {
                "timestamp": ts,
                "event": "project_imported",
                "stage": start_stage,
                "detail": (
                    f"Imported '{args.name}' [pack={args.pack}, track={track}, start_at={start_stage}, "
                    f"seeded_rtm_rows={len(rtm_rows)}] from {', '.join(imported_sources)}"
                ),
            }
        ],
    }

    (project_dir / "state.json").write_text(
        json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print(f"[OK] Project imported mid-pipeline: {project_dir}")
    print(f"     Pack / Domain:  {args.pack} / {domain}")
    print(f"     Track:          {track} ({' -> '.join(active_stages)})")
    print(f"     Start Stage:    {start_stage} (Stop at: {stop_at})")
    print(f"     RTM Auto-Seed:  {len(rtm_rows)} rows written to {project_dir / 'rtm.csv'}")
    print(f"     Next step:      Review rtm.csv and proceed directly with stage '{start_stage}'.")


if __name__ == "__main__":
    main()
