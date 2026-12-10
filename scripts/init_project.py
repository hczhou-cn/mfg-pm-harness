#!/usr/bin/env python3
"""Initialize a new product delivery project in Harness v2.0 (Domain Packs + Tracks + Stack Presets)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from harness_core import (
    ALL_STAGES,
    PROJECTS_DIR,
    STAGE_IDS,
    TEMPLATES_DIR,
    TRACKS,
    list_packs,
    list_stacks,
    load_pack,
    now_iso,
    resolve_stop_stage,
    today_str,
)


def hydrate_template(template_path: Path, replacements: dict) -> str:
    text = template_path.read_text(encoding="utf-8")
    for key, val in replacements.items():
        text = text.replace(f"{{{{{key}}}}}", str(val))
    return text


def validate_slug(slug: str) -> None:
    if not re.match(r"^[a-z0-9][a-z0-9_-]{1,63}$", slug):
        sys.exit(
            f"[ERROR] Invalid --slug '{slug}'. "
            "Use lowercase letters, digits, hyphens or underscores (2-64 chars, e.g. 'crm-lead-hub')."
        )


def print_catalog() -> None:
    print("=== Available Domain Packs (packs/) ===")
    for pid in list_packs():
        p = load_pack(pid)
        domains = ", ".join(p.get("valid_domains", []))
        print(
            f"  - {pid:<12} | {p.get('name')} "
            f"(default track: {p.get('default_track')}, stack: {p.get('default_stack')})"
        )
        print(f"    Domains: {domains}")
    print("\n=== Available Pipeline Tracks ===")
    for tid, tinfo in TRACKS.items():
        st = " -> ".join(tinfo["stages"])
        print(f"  - {tid:<12} | {tinfo['name']}: {st}")
        print(f"    {tinfo['description']}")
    print("\n=== Available Stack Presets (stacks/) ===")
    print("  - " + ", ".join(list_stacks()))


def main() -> None:
    available_packs = list_packs()
    available_stacks = list_stacks()

    parser = argparse.ArgumentParser(
        description="Initialize a new project workspace under projects/<slug>/ (Harness v2.0)."
    )
    parser.add_argument("--list-presets", action="store_true", help="List available packs, tracks, and stacks")
    parser.add_argument("--slug", help="Project folder slug (kebab-case)")
    parser.add_argument("--name", help="Human-readable project name")
    parser.add_argument(
        "--pack",
        default=None,
        choices=available_packs,
        help=f"Domain pack (default: mfg-b2b). Available: {', '.join(available_packs)}",
    )
    parser.add_argument(
        "--track",
        default=None,
        choices=list(TRACKS.keys()),
        help="Pipeline track: lite | standard | enterprise (defaults to pack's default_track)",
    )
    parser.add_argument(
        "--domain",
        default=None,
        help="Business domain tag (e.g. MES, QMS, SaaS, Agent, MicroSaaS; defaults to pack default)",
    )
    parser.add_argument(
        "--stack",
        default=None,
        choices=available_stacks,
        help=f"Target 05_app stack preset (defaults to pack default). Available: {', '.join(available_stacks)}",
    )
    parser.add_argument(
        "--stop-at",
        default=None,
        choices=STAGE_IDS,
        help="Target stop stage for this run (defaults to last stage of chosen track)",
    )
    parser.add_argument("--owner", default="PM", help="Product Manager / owner name")
    parser.add_argument(
        "--seed-all-templates",
        action="store_true",
        help="Also pre-populate unstarted templates for active stages",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing state.json and starter files if project directory exists",
    )
    args = parser.parse_args()

    if args.list_presets:
        print_catalog()
        return

    if not args.slug or not args.name:
        parser.error("--slug and --name are required (unless using --list-presets).")

    validate_slug(args.slug)

    pack_id = args.pack or "mfg-b2b"
    pack = load_pack(pack_id)
    track = args.track or pack.get("default_track", "enterprise")
    active_stages = list(TRACKS[track]["stages"])
    domain = args.domain or pack.get("default_domain", "General")
    stack = args.stack or pack.get("default_stack", "python-sqlite")
    stop_at = resolve_stop_stage(track, args.stop_at)
    start_stage = active_stages[0]

    valid_domains = pack.get("valid_domains", [])
    domain_note = None
    if valid_domains and domain not in valid_domains:
        domain_note = (
            f"[NOTE] Domain '{domain}' is a custom tag outside pack '{pack_id}' suggested list "
            f"({', '.join(valid_domains)}). Proceeding cleanly."
        )

    project_dir = PROJECTS_DIR / args.slug
    if project_dir.exists() and not args.force:
        sys.exit(
            f"[ERROR] Project directory already exists: {project_dir}\n"
            "Use --force to re-initialize, or choose a different --slug."
        )

    # Create directory structure
    subdirs = ["03_prototype", "05_app", "exports", "changes"]
    if "04_testcases" in active_stages:
        subdirs.append("04_testcases")
    for sub in subdirs:
        (project_dir / sub).mkdir(parents=True, exist_ok=True)

    replacements = {
        "PROJECT_NAME": args.name,
        "PROJECT_SLUG": args.slug,
        "PACK": pack_id,
        "TRACK": track,
        "DOMAIN": domain,
        "STACK": stack,
        "TARGET_STOP_STAGE": stop_at,
        "DATE": today_str(),
    }

    # Seed intake template (use lightweight template for lite track)
    intake_tpl_name = "intake_lite_template.md" if track == "lite" else "intake_template.md"
    intake_tpl = TEMPLATES_DIR / intake_tpl_name
    if not intake_tpl.exists():
        intake_tpl = TEMPLATES_DIR / "intake_template.md"
    if intake_tpl.exists():
        (project_dir / "00_intake.md").write_text(
            hydrate_template(intake_tpl, replacements), encoding="utf-8"
        )

    rtm_tpl = TEMPLATES_DIR / "rtm_template.csv"
    if rtm_tpl.exists():
        (project_dir / "rtm.csv").write_text(
            rtm_tpl.read_text(encoding="utf-8"), encoding="utf-8"
        )

    if args.seed_all_templates:
        tpl_map = [
            ("01_brd", "brd_template.md", "01_brd.md"),
            ("02_prd", "prd_template.md", "02_prd.md"),
            ("04_testcases", "testcase_template.csv", "04_testcases/testcases.csv"),
        ]
        for st_id, tpl_name, dest_rel in tpl_map:
            if st_id not in active_stages:
                continue
            tpl_file = TEMPLATES_DIR / tpl_name
            if tpl_file.exists():
                dest = project_dir / dest_rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(hydrate_template(tpl_file, replacements), encoding="utf-8")

    ts = now_iso()
    stages_state = {}
    for stage_id, label, artifacts, _ in ALL_STAGES:
        if stage_id not in active_stages:
            st_status = "skipped"
            st_ver = None
        elif stage_id == start_stage:
            st_status = "in_progress"
            st_ver = "v0.1"
        else:
            st_status = "pending"
            st_ver = None
        stages_state[stage_id] = {
            "label": label,
            "status": st_status,
            "version": st_ver,
            "artifacts": artifacts,
            "gate_check": None,
            "approvals": [],
        }

    state = {
        "schema_version": "2.0",
        "project_slug": args.slug,
        "project_name": args.name,
        "pack": pack_id,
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
        "stages": stages_state,
        "changes": [],
        "history": [
            {
                "timestamp": ts,
                "event": "project_initialized",
                "stage": start_stage,
                "detail": (
                    f"Initialized '{args.name}' [pack={pack_id}, track={track}, "
                    f"domain={domain}, stack={stack}, stop_at={stop_at}]"
                ),
            }
        ],
    }

    (project_dir / "state.json").write_text(
        json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    if domain_note:
        print(domain_note)
    print(f"[OK] Project initialized: {project_dir}")
    print(f"     Name:          {args.name}")
    print(f"     Pack / Domain: {pack_id} / {domain}")
    print(f"     Track:         {track} ({' -> '.join(active_stages)})")
    print(f"     Stack preset:  {stack}")
    print(f"     Stop at:       {stop_at}")
    print(f"     Principles:    {pack.get('principles_file')}")
    print(f"     Next step:     Edit {project_dir / '00_intake.md'} and run:")
    print(
        f"                    python3 scripts/gate_check.py --project {args.slug} --stage {start_stage} --update-state"
    )


if __name__ == "__main__":
    main()
