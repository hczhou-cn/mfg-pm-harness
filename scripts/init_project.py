#!/usr/bin/env python3
"""Initialize a new manufacturing B2B PM project in mfg-pm-harness."""

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

STAGES = [
    ("00_intake", "需求采集与痛点结构化", ["00_intake.md"]),
    ("01_brd", "商业需求文档 (BRD)", ["01_brd.md", "rtm.csv"]),
    ("02_prd", "产品需求文档 (PRD)", ["02_prd.md", "rtm.csv"]),
    ("03_prototype", "高保真交互原型", ["03_prototype/index.html", "03_prototype/README.md"]),
    (
        "04_testcases",
        "测试用例与 UAT 验收清单",
        [
            "04_testcases/testcases.md",
            "04_testcases/testcases.csv",
            "04_testcases/uat_checklist.md",
        ],
    ),
    ("05_app", "全栈软件实现与交付", ["05_app/README.md", "05_app/WALKTHROUGH.md"]),
]
STAGE_IDS = [s[0] for s in STAGES]
VALID_DOMAINS = ["MES", "QMS", "WMS", "EAM", "APS", "PLM", "SRM", "IIoT", "EHS", "General"]


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def hydrate_template(template_path: Path, replacements: dict) -> str:
    text = template_path.read_text(encoding="utf-8")
    for key, val in replacements.items():
        text = text.replace(f"{{{{{key}}}}}", val)
    return text


def validate_slug(slug: str) -> None:
    if not re.match(r"^[a-z0-9][a-z0-9_-]{1,63}$", slug):
        sys.exit(
            f"[ERROR] Invalid --slug '{slug}'. "
            "Use lowercase letters, digits, hyphens or underscores (2-64 chars, e.g. 'qms-iqc-workbench')."
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Initialize a new project workspace under projects/<slug>/."
    )
    parser.add_argument("--slug", required=True, help="Project folder slug (kebab-case)")
    parser.add_argument("--name", required=True, help="Human-readable project name")
    parser.add_argument(
        "--domain",
        default="MES",
        choices=VALID_DOMAINS,
        help="Manufacturing B2B business domain (default: MES)",
    )
    parser.add_argument(
        "--stop-at",
        default="05_app",
        choices=STAGE_IDS,
        help="Target stop stage for this run (default: 05_app)",
    )
    parser.add_argument("--owner", default="PM", help="Product Manager / owner name")
    parser.add_argument(
        "--seed-all-templates",
        action="store_true",
        help="Also pre-populate unstarted 01_brd.md, 02_prd.md, and testcases.csv templates",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing state.json and starter files if project directory exists",
    )
    args = parser.parse_args()

    validate_slug(args.slug)

    root_dir = Path(__file__).resolve().parent.parent
    templates_dir = root_dir / "templates"
    project_dir = root_dir / "projects" / args.slug

    if project_dir.exists() and not args.force:
        sys.exit(
            f"[ERROR] Project directory already exists: {project_dir}\n"
            "Use --force to re-initialize, or choose a different --slug."
        )

    # Create directory structure
    for sub in ["03_prototype", "04_testcases", "05_app", "exports"]:
        (project_dir / sub).mkdir(parents=True, exist_ok=True)

    replacements = {
        "PROJECT_NAME": args.name,
        "PROJECT_SLUG": args.slug,
        "DOMAIN": args.domain,
        "TARGET_STOP_STAGE": args.stop_at,
        "DATE": today_str(),
    }

    # Always seed 00_intake.md and rtm.csv
    intake_tpl = templates_dir / "intake_template.md"
    if intake_tpl.exists():
        (project_dir / "00_intake.md").write_text(
            hydrate_template(intake_tpl, replacements), encoding="utf-8"
        )

    rtm_tpl = templates_dir / "rtm_template.csv"
    if rtm_tpl.exists():
        (project_dir / "rtm.csv").write_text(
            rtm_tpl.read_text(encoding="utf-8"), encoding="utf-8"
        )

    if args.seed_all_templates:
        for tpl_name, dest_rel in [
            ("brd_template.md", "01_brd.md"),
            ("prd_template.md", "02_prd.md"),
            ("testcase_template.csv", "04_testcases/testcases.csv"),
        ]:
            tpl_file = templates_dir / tpl_name
            if tpl_file.exists():
                (project_dir / dest_rel).write_text(
                    hydrate_template(tpl_file, replacements), encoding="utf-8"
                )

    ts = now_iso()
    stages_state = {}
    for idx, (stage_id, label, artifacts) in enumerate(STAGES):
        stages_state[stage_id] = {
            "label": label,
            "status": "in_progress" if idx == 0 else "pending",
            "version": "v0.1" if idx == 0 else None,
            "artifacts": artifacts,
            "gate_check": None,
            "approvals": [],
        }

    state = {
        "schema_version": "1.0",
        "project_slug": args.slug,
        "project_name": args.name,
        "domain": args.domain,
        "owner": args.owner,
        "created_at": ts,
        "updated_at": ts,
        "current_stage": "00_intake",
        "target_stop_stage": args.stop_at,
        "status": "in_progress",
        "stages": stages_state,
        "history": [
            {
                "timestamp": ts,
                "event": "project_initialized",
                "stage": "00_intake",
                "detail": f"Initialized project '{args.name}' ({args.domain}), target_stop_stage={args.stop_at}",
            }
        ],
    }

    (project_dir / "state.json").write_text(
        json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print(f"[OK] Project initialized: {project_dir}")
    print(f"     Name:       {args.name}")
    print(f"     Domain:     {args.domain}")
    print(f"     Start:      00_intake")
    print(f"     Stop at:    {args.stop_at}")
    print(f"     Next step:  Edit {project_dir / '00_intake.md'} and run:")
    print(f"                 python3 scripts/gate_check.py --project {args.slug} --stage 00_intake --update-state")


if __name__ == "__main__":
    main()
