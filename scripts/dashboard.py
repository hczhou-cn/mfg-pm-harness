#!/usr/bin/env python3
"""Multi-project portfolio dashboard for Harness v2.0 (terminal table, JSON, and HTML)."""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from typing import Dict, List

from harness_core import (
    PROJECTS_DIR,
    compute_rtm_stats,
    get_active_stages,
    get_project_pack_id,
    get_project_track,
    load_rtm_rows,
    now_iso,
)


def next_action_hint(state: dict) -> str:
    slug = state["project_slug"]
    status = state.get("status", "in_progress")
    cur = state.get("current_stage", "00_intake")
    if status == "completed":
        return f"已完成 · 可用 impact.py 发起二期迭代"
    if status == "parked":
        return f"已停靠({cur}) · --set-stop-at 恢复推进"
    if status == "awaiting_review":
        return f"待 PM 拍板({cur}) · --record-decision"
    st_status = state.get("stages", {}).get(cur, {}).get("status")
    if st_status == "gate_failed":
        return f"门控未过({cur}) · 修复后重跑 gate_check"
    return f"进行中({cur}) · 完善交付物并跑 gate_check"


def collect_projects(
    status_filter: str | None = None, pack_filter: str | None = None
) -> List[Dict]:
    items = []
    if not PROJECTS_DIR.exists():
        return items

    for proj_dir in sorted(PROJECTS_DIR.iterdir()):
        state_path = proj_dir / "state.json"
        if not proj_dir.is_dir() or not state_path.exists():
            continue
        state = json.loads(state_path.read_text(encoding="utf-8"))
        pack_id = get_project_pack_id(state)
        track = get_project_track(state)
        status = state.get("status", "unknown")

        if status_filter and status != status_filter:
            continue
        if pack_filter and pack_id != pack_filter:
            continue

        active = get_active_stages(state)
        stages = state.get("stages", {})
        approved_cnt = sum(
            1 for s in active if stages.get(s, {}).get("status") == "approved"
        )
        rtm_rows = load_rtm_rows(proj_dir / "rtm.csv")
        rtm = compute_rtm_stats(rtm_rows)
        cr_dir = proj_dir / "changes"
        cr_count = len(list(cr_dir.glob("CR-*.md"))) if cr_dir.exists() else 0

        items.append(
            {
                "slug": state.get("project_slug", proj_dir.name),
                "name": state.get("project_name", proj_dir.name),
                "pack": pack_id,
                "domain": state.get("domain", "-"),
                "track": track,
                "stack": state.get("stack", "python-sqlite"),
                "current_stage": state.get("current_stage", "-"),
                "target_stop_stage": state.get("target_stop_stage", "-"),
                "status": status,
                "progress": f"{approved_cnt}/{len(active)}",
                "approved_stages": approved_cnt,
                "total_active_stages": len(active),
                "rtm": rtm,
                "cr_count": cr_count,
                "updated_at": (state.get("updated_at") or "")[:19].replace("T", " "),
                "next_action": next_action_hint(state),
            }
        )
    return items


def render_html_dashboard(items: List[Dict], generated_at: str) -> str:
    esc = html.escape
    total = len(items)
    completed = sum(1 for x in items if x["status"] == "completed")
    parked = sum(1 for x in items if x["status"] == "parked")
    active_cnt = sum(1 for x in items if x["status"] in ("in_progress", "awaiting_review"))

    rows_html = []
    for x in items:
        st_cls = f"st-{x['status']}"
        rtm = x["rtm"]
        pct = int((x["approved_stages"] / max(x["total_active_stages"], 1)) * 100)
        rows_html.append(
            f"""<tr>
              <td><strong>{esc(x['name'])}</strong><br><code>{esc(x['slug'])}</code></td>
              <td><span class="tag">{esc(x['pack'])}</span><br><small>{esc(x['domain'])}</small></td>
              <td><code>{esc(x['track'])}</code><br><small>{esc(x['stack'])}</small></td>
              <td><code>{esc(x['current_stage'])}</code> → <code>{esc(x['target_stop_stage'])}</code></td>
              <td><span class="badge {st_cls}">{esc(x['status'])}</span></td>
              <td>
                <div class="bar"><div class="fill" style="width:{pct}%"></div></div>
                <small>{esc(x['progress'])} ({pct}%)</small>
              </td>
              <td>FR:{rtm['fr_count']} · UI:{rtm['ui_covered']} · TC:{rtm['tc_covered']} · Pass:{rtm['verified']}</td>
              <td>{esc(x['next_action'])}</td>
              <td><small>{esc(x['updated_at'])}</small></td>
            </tr>"""
        )

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>PM Delivery Harness — 多项目总览面板</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", sans-serif; margin: 0; background: #f8fafc; color: #0f172a; }}
    header {{ background: #0f172a; color: #f8fafc; padding: 22px 32px; border-bottom: 3px solid #0284c7; }}
    header h1 {{ margin: 0; font-size: 22px; }}
    header p {{ margin: 6px 0 0; color: #94a3b8; font-size: 13px; }}
    main {{ max-width: 1280px; margin: 24px auto; padding: 0 24px 48px; }}
    .kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin-bottom: 20px; }}
    .kpi {{ background: #fff; border: 1px solid #cbd5e1; border-radius: 10px; padding: 14px 18px; }}
    .kpi .num {{ font-size: 26px; font-weight: 700; }}
    .kpi .lbl {{ font-size: 12px; color: #475569; }}
    .card {{ background: #fff; border: 1px solid #cbd5e1; border-radius: 10px; padding: 18px; overflow-x: auto; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ border-bottom: 1px solid #e2e8f0; padding: 10px 12px; text-align: left; vertical-align: middle; }}
    th {{ background: #f1f5f9; font-weight: 600; }}
    code {{ background: #f1f5f9; padding: 1px 5px; border-radius: 4px; font-size: 12px; }}
    .tag {{ display: inline-block; padding: 2px 8px; border-radius: 999px; background: #e0f2fe; color: #0369a1; font-size: 11px; font-weight: 600; }}
    .badge {{ display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 11px; font-weight: 700; }}
    .st-completed {{ background: #dcfce7; color: #15803d; }}
    .st-parked {{ background: #fef3c7; color: #b45309; }}
    .st-in_progress {{ background: #dbeafe; color: #1d4ed8; }}
    .st-awaiting_review {{ background: #f3e8ff; color: #7e22ce; }}
    .bar {{ width: 90px; height: 7px; background: #e2e8f0; border-radius: 999px; overflow: hidden; margin-bottom: 3px; }}
    .fill {{ height: 100%; background: #0284c7; }}
  </style>
</head>
<body>
  <header>
    <h1>PM Delivery Harness v2.0 — 多项目组合总览面板</h1>
    <p>生成时间：{esc(generated_at)} · 共扫描 {total} 个项目</p>
  </header>
  <main>
    <div class="kpis">
      <div class="kpi"><div class="num">{total}</div><div class="lbl">项目总数</div></div>
      <div class="kpi"><div class="num">{active_cnt}</div><div class="lbl">推进中 / 待评审</div></div>
      <div class="kpi"><div class="num">{parked}</div><div class="lbl">已停靠 (Parked)</div></div>
      <div class="kpi"><div class="num">{completed}</div><div class="lbl">已完结 (Completed)</div></div>
    </div>
    <div class="card">
      <table>
        <thead>
          <tr>
            <th>项目</th><th>领域包 / 域</th><th>赛道 / 技术栈</th>
            <th>当前 → 目标</th><th>状态</th><th>阶段进度</th>
            <th>RTM 覆盖</th><th>建议下一步</th><th>更新时间</th>
          </tr>
        </thead>
        <tbody>{''.join(rows_html) or '<tr><td colspan="9" style="text-align:center;color:#64748b;">暂无项目</td></tr>'}</tbody>
      </table>
    </div>
  </main>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Show portfolio dashboard for all projects in projects/.")
    parser.add_argument("--status", default=None, help="Filter by status (in_progress|awaiting_review|parked|completed)")
    parser.add_argument("--pack", default=None, help="Filter by domain pack (mfg-b2b|b2b-saas|ai-native|indie-mvp)")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    parser.add_argument(
        "--html",
        nargs="?",
        const=str(PROJECTS_DIR / "dashboard.html"),
        default=None,
        help="Export standalone interactive HTML dashboard (default: projects/dashboard.html)",
    )
    args = parser.parse_args()

    items = collect_projects(status_filter=args.status, pack_filter=args.pack)
    ts = now_iso()

    html_path_str = None
    if args.html:
        out_path = Path(args.html)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(render_html_dashboard(items, ts), encoding="utf-8")
        html_path_str = str(out_path)
        if not args.json:
            print(f"[OK] HTML dashboard exported: {out_path}")

    if args.json:
        print(
            json.dumps(
                {
                    "generated_at": ts,
                    "count": len(items),
                    "html_path": html_path_str,
                    "projects": items,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    print("=" * 110)
    print(f"HARNESS PORTFOLIO DASHBOARD v2.0 | Total Projects: {len(items)} | {ts}")
    print("=" * 110)
    if not items:
        print("  (No projects found under projects/. Run scripts/init_project.py to start one.)")
        print("=" * 110)
        return

    header = f"{'SLUG':<22} {'PACK':<11} {'TRACK':<11} {'STAGE->STOP':<25} {'STATUS':<15} {'PROG':<6} {'RTM (FR/UI/TC/OK)':<18}"
    print(header)
    print("-" * 110)
    for x in items:
        st_pair = f"{x['current_stage']}->{x['target_stop_stage']}"
        rtm = x["rtm"]
        rtm_s = f"{rtm['fr_count']}/{rtm['ui_covered']}/{rtm['tc_covered']}/{rtm['verified']}"
        print(
            f"{x['slug']:<22} {x['pack']:<11} {x['track']:<11} {st_pair:<25} "
            f"{x['status']:<15} {x['progress']:<6} {rtm_s:<18}"
        )
        print(f"   └─ {x['name']} | Stack: {x['stack']} | CRs: {x['cr_count']} | Next: {x['next_action']}")
    print("=" * 110)


if __name__ == "__main__":
    main()
