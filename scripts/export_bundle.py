#!/usr/bin/env python3
"""Package partial or full deliverables up to any stop stage for mfg-pm-harness."""

import argparse
import csv
import html
import json
import shutil
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

STAGE_ORDER = [
    ("00_intake", "需求采集与痛点结构化", ["00_intake.md"]),
    ("01_brd", "商业需求文档 (BRD)", ["01_brd.md"]),
    ("02_prd", "产品需求文档 (PRD)", ["02_prd.md"]),
    ("03_prototype", "高保真交互原型", ["03_prototype"]),
    ("04_testcases", "测试用例与 UAT 验收清单", ["04_testcases"]),
    ("05_app", "全栈软件实现与交付", ["05_app"]),
]
STAGE_IDS = [s[0] for s in STAGE_ORDER]
EXCLUDED_NAMES = {"node_modules", ".venv", "venv", "__pycache__", ".git", ".DS_Store", "exports"}


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def load_rtm_rows(rtm_path: Path) -> List[Dict[str, str]]:
    if not rtm_path.exists():
        return []
    with rtm_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return [
            {k: (v or "").strip() for k, v in row.items()}
            for row in reader
            if any((v or "").strip() for v in row.values())
        ]


def compute_rtm_stats(rtm_rows: List[Dict[str, str]]) -> dict:
    brs = {r["br_id"] for r in rtm_rows if r.get("br_id")}
    fr_rows = [r for r in rtm_rows if r.get("fr_id")]
    p0_rows = [r for r in fr_rows if r.get("priority", "").upper() == "P0"]
    ui_cov = sum(1 for r in fr_rows if r.get("ui_id"))
    tc_cov = sum(1 for r in fr_rows if r.get("tc_ids"))
    code_cov = sum(1 for r in fr_rows if r.get("code_module"))
    ver_cov = sum(
        1 for r in fr_rows if "pass" in (r.get("verification_status") or "").lower()
    )
    return {
        "br_count": len(brs),
        "fr_count": len(fr_rows),
        "p0_count": len(p0_rows),
        "ui_covered": ui_cov,
        "tc_covered": tc_cov,
        "code_covered": code_cov,
        "verified": ver_cov,
    }


def copy_clean(src: Path, dst: Path) -> List[str]:
    """Copy a file or directory while excluding junk directories; return relative file paths."""
    copied = []
    if src.is_file():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copied.append(dst.name)
    elif src.is_dir():
        for item in sorted(src.rglob("*")):
            if any(part in EXCLUDED_NAMES for part in item.relative_to(src).parts):
                continue
            if item.is_file():
                rel = item.relative_to(src)
                target = dst / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, target)
                copied.append(str(Path(src.name) / rel))
    return copied


def render_delivery_summary_md(
    state: dict,
    up_to: str,
    included_files: List[str],
    rtm_rows: List[Dict[str, str]],
    rtm_stats: dict,
    exported_at: str,
) -> str:
    up_to_idx = STAGE_IDS.index(up_to)
    mode_label = "全流程完结交付" if up_to == "05_app" else f"阶段停靠交付（止于 `{up_to}`）"
    next_stage = STAGE_IDS[up_to_idx + 1] if up_to_idx + 1 < len(STAGE_IDS) else None

    lines = [
        f"# 阶段交付总览（Delivery Summary）— {state['project_name']}",
        "",
        f"> **项目标识**：`{state['project_slug']}`  ",
        f"> **所属业务域**：{state['domain']}  ",
        f"> **交付模式**：{mode_label}  ",
        f"> **项目负责人**：{state.get('owner', 'PM')}  ",
        f"> **导出时间**：{exported_at}",
        "",
        "---",
        "",
        "## 1. 流水线阶段进度总览",
        "",
        "| 阶段 ID | 阶段名称 | 本次是否纳入 | 状态 | 版本 | 门控自检 | 最新审批备注 |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :--- |",
    ]

    for idx, (st_id, st_label, _) in enumerate(STAGE_ORDER):
        st_info = state["stages"].get(st_id, {})
        included = "✅ 已纳入" if idx <= up_to_idx else "⏸ 未启动/待续"
        status = st_info.get("status", "pending")
        version = st_info.get("version") or "-"
        gc = st_info.get("gate_check")
        gc_str = "PASS" if (gc and gc.get("passed")) else ("FAIL" if gc else "-")
        approvals = st_info.get("approvals") or []
        last_comment = approvals[-1].get("comment", "-") if approvals else "-"
        lines.append(
            f"| `{st_id}` | {st_label} | {included} | `{status}` | `{version}` | `{gc_str}` | {last_comment} |"
        )

    lines += [
        "",
        "## 2. 本次打包交付物清单",
        "",
    ]
    if included_files:
        for f in included_files:
            lines.append(f"- `{f}`")
    else:
        lines.append("- （无匹配交付文件）")

    lines += [
        "",
        "## 3. 端到端需求追溯覆盖率（RTM）",
        "",
        f"- **商业需求（BR）总数**：{rtm_stats['br_count']}",
        f"- **功能需求（FR）总数**：{rtm_stats['fr_count']}（其中 P0：{rtm_stats['p0_count']}）",
        f"- **原型视图覆盖（UI）**：{rtm_stats['ui_covered']}/{rtm_stats['fr_count']}",
        f"- **测试用例覆盖（TC）**：{rtm_stats['tc_covered']}/{rtm_stats['fr_count']}",
        f"- **代码实现与验证**：已登记模块 {rtm_stats['code_covered']}/{rtm_stats['fr_count']}，验证通过 {rtm_stats['verified']}/{rtm_stats['fr_count']}",
        "",
    ]

    if rtm_rows:
        lines += [
            "| PAIN | BR | FR | 优先级 | 功能标题 | UI | TC | 代码模块 | 验证状态 |",
            "| :--- | :--- | :--- | :---: | :--- | :--- | :--- | :--- | :--- |",
        ]
        for r in rtm_rows:
            lines.append(
                f"| `{r.get('pain_id') or '-'}` | `{r.get('br_id') or '-'}` | `{r.get('fr_id') or '-'}` | "
                f"{r.get('priority') or '-'} | {r.get('fr_title') or '-'} | `{r.get('ui_id') or '-'}` | "
                f"`{r.get('tc_ids') or '-'}` | `{r.get('code_module') or '-'}` | {r.get('verification_status') or '-'} |"
            )

    lines += [
        "",
        "## 4. 后续恢复推进指引",
        "",
    ]
    if next_stage:
        lines += [
            f"本项目当前安全停靠于 `{up_to}`。当评审完成、需要继续推进至下一阶段 `{next_stage}` 或最终阶段时，只需运行：",
            "",
            "```bash",
            f"python3 scripts/gate_check.py --project {state['project_slug']} --set-stop-at 05_app",
            "```",
            "",
            f"随后在对话中告知 Agent：**“恢复项目 `{state['project_slug']}`，继续进入 `{next_stage}` 阶段”** 即可无缝续接上下文与 RTM 矩阵。",
        ]
    else:
        lines.append("本项目已完成全部 6 个工程阶段交付。如需二期迭代，可基于当前版本创建新需求分支或执行受控回退。")

    return "\n".join(lines) + "\n"


def render_index_html(
    state: dict,
    up_to: str,
    included_files: List[str],
    rtm_rows: List[Dict[str, str]],
    rtm_stats: dict,
    exported_at: str,
) -> str:
    up_to_idx = STAGE_IDS.index(up_to)
    esc = html.escape
    has_prototype = any(f == "03_prototype/index.html" for f in included_files)

    stage_steps_html = []
    for idx, (st_id, st_label, _) in enumerate(STAGE_ORDER):
        st_info = state["stages"].get(st_id, {})
        ver = st_info.get("version") or "-"
        status = st_info.get("status", "pending")
        if idx < up_to_idx:
            cls = "step done"
        elif idx == up_to_idx:
            cls = "step active"
        else:
            cls = "step pending"
        stage_steps_html.append(
            f"""<div class="{cls}">
              <div class="step-id">{esc(st_id)}</div>
              <div class="step-label">{esc(st_label)}</div>
              <div class="step-meta">{esc(status)} · {esc(ver)}</div>
            </div>"""
        )

    file_cards_html = []
    for f in included_files:
        badge = f.split("/")[0]
        file_cards_html.append(
            f"""<a class="file-card" href="{esc(f)}" target="_blank">
              <span class="file-tag">{esc(badge)}</span>
              <span class="file-path">{esc(f)}</span>
            </a>"""
        )

    rtm_rows_json = json.dumps(rtm_rows, ensure_ascii=False)
    mode_badge = "全流程完结交付" if up_to == "05_app" else f"阶段停靠交付 · {up_to}"

    proto_cta = (
        '<a class="btn-primary" href="03_prototype/index.html" target="_blank">打开高保真交互原型 →</a>'
        if has_prototype
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc(state['project_name'])} — mfg-pm-harness 交付索引</title>
  <style>
    :root {{
      --bg: #f1f5f9;
      --surface: #ffffff;
      --ink: #0f172a;
      --muted: #475569;
      --border: #cbd5e1;
      --accent: #0284c7;
      --accent-dark: #0369a1;
      --ok: #15803d;
      --ok-bg: #dcfce7;
      --warn: #b45309;
      --warn-bg: #fef3c7;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif;
      background: var(--bg);
      color: var(--ink);
      line-height: 1.55;
    }}
    header {{
      background: #0f172a;
      color: #f8fafc;
      padding: 24px 32px;
      border-bottom: 3px solid var(--accent);
    }}
    .header-inner {{
      max-width: 1180px;
      margin: 0 auto;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 16px;
    }}
    .badges {{ display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 8px; }}
    .badge {{
      display: inline-block;
      padding: 3px 10px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 600;
      background: #1e293b;
      color: #38bdf8;
      border: 1px solid #334155;
    }}
    .badge.mode {{ background: #0284c7; color: #fff; border-color: #0284c7; }}
    h1 {{ margin: 0; font-size: 24px; }}
    .sub {{ color: #94a3b8; font-size: 13px; margin-top: 4px; }}
    .btn-primary {{
      display: inline-block;
      background: var(--accent);
      color: #fff;
      text-decoration: none;
      padding: 10px 18px;
      border-radius: 8px;
      font-weight: 600;
      font-size: 14px;
    }}
    .btn-primary:hover {{ background: var(--accent-dark); }}
    main {{ max-width: 1180px; margin: 24px auto; padding: 0 24px 48px; }}
    section {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 20px 24px;
      margin-bottom: 20px;
    }}
    h2 {{ margin: 0 0 14px; font-size: 17px; border-left: 4px solid var(--accent); padding-left: 10px; }}
    .pipeline {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
      gap: 10px;
    }}
    .step {{
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 12px;
      background: #f8fafc;
    }}
    .step.done {{ border-color: #86efac; background: #f0fdf4; }}
    .step.active {{ border-color: var(--accent); background: #e0f2fe; box-shadow: 0 0 0 2px rgba(2,132,199,0.15); }}
    .step.pending {{ opacity: 0.6; }}
    .step-id {{ font-family: ui-monospace, SFMono-Regular, monospace; font-size: 12px; font-weight: 700; color: var(--accent-dark); }}
    .step-label {{ font-size: 13px; font-weight: 600; margin: 4px 0; }}
    .step-meta {{ font-size: 11px; color: var(--muted); }}
    .kpis {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
      gap: 12px;
      margin-bottom: 16px;
    }}
    .kpi {{
      background: #f8fafc;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 12px 14px;
    }}
    .kpi .num {{ font-size: 22px; font-weight: 700; font-variant-numeric: tabular-nums; }}
    .kpi .lbl {{ font-size: 12px; color: var(--muted); }}
    .files-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
      gap: 10px;
    }}
    .file-card {{
      display: flex;
      flex-direction: column;
      gap: 4px;
      padding: 12px;
      border: 1px solid var(--border);
      border-radius: 8px;
      text-decoration: none;
      color: var(--ink);
      background: #f8fafc;
    }}
    .file-card:hover {{ border-color: var(--accent); background: #f0f9ff; }}
    .file-tag {{ font-size: 11px; color: var(--accent-dark); font-weight: 700; font-family: ui-monospace, monospace; }}
    .file-path {{ font-size: 13px; font-family: ui-monospace, monospace; word-break: break-all; }}
    .filter-bar {{ display: flex; gap: 10px; margin-bottom: 12px; flex-wrap: wrap; }}
    .filter-bar input, .filter-bar select {{
      padding: 7px 10px;
      border: 1px solid var(--border);
      border-radius: 6px;
      font-size: 13px;
    }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ border: 1px solid var(--border); padding: 8px 10px; text-align: left; }}
    th {{ background: #f1f5f9; font-weight: 600; }}
    code {{ font-family: ui-monospace, SFMono-Regular, monospace; font-size: 12px; background: #f1f5f9; padding: 1px 4px; border-radius: 4px; }}
  </style>
</head>
<body>
  <header>
    <div class="header-inner">
      <div>
        <div class="badges">
          <span class="badge">mfg-pm-harness</span>
          <span class="badge">{esc(state['domain'])}</span>
          <span class="badge mode">{esc(mode_badge)}</span>
        </div>
        <h1>{esc(state['project_name'])}</h1>
        <div class="sub">Slug: {esc(state['project_slug'])} · 负责人: {esc(state.get('owner', 'PM'))} · 导出时间: {esc(exported_at)}</div>
      </div>
      <div>
        {proto_cta}
        <a class="btn-primary" style="background:#334155;margin-left:8px;" href="delivery_summary.md" target="_blank">查看交付总览 MD</a>
      </div>
    </div>
  </header>
  <main>
    <section>
      <h2>流水线阶段进度</h2>
      <div class="pipeline">{''.join(stage_steps_html)}</div>
    </section>

    <section>
      <h2>本次交付物清单（{len(included_files)} 项）</h2>
      <div class="files-grid">{''.join(file_cards_html)}</div>
    </section>

    <section>
      <h2>端到端需求追溯矩阵（RTM）</h2>
      <div class="kpis">
        <div class="kpi"><div class="num">{rtm_stats['br_count']}</div><div class="lbl">商业需求 (BR)</div></div>
        <div class="kpi"><div class="num">{rtm_stats['fr_count']}</div><div class="lbl">功能需求 (FR / P0: {rtm_stats['p0_count']})</div></div>
        <div class="kpi"><div class="num">{rtm_stats['ui_covered']}/{rtm_stats['fr_count']}</div><div class="lbl">原型覆盖 (UI)</div></div>
        <div class="kpi"><div class="num">{rtm_stats['tc_covered']}/{rtm_stats['fr_count']}</div><div class="lbl">用例覆盖 (TC)</div></div>
        <div class="kpi"><div class="num">{rtm_stats['verified']}/{rtm_stats['fr_count']}</div><div class="lbl">自动化验证通过</div></div>
      </div>
      <div class="filter-bar">
        <input id="q" type="text" placeholder="按编号或功能名称搜索（如 BR-01 / FR-001）..." oninput="renderRtm()" />
        <select id="prio" onchange="renderRtm()">
          <option value="">全部优先级</option>
          <option value="P0">仅 P0</option>
          <option value="P1">仅 P1</option>
          <option value="P2">仅 P2</option>
        </select>
      </div>
      <div style="overflow-x:auto;">
        <table>
          <thead>
            <tr>
              <th>PAIN</th><th>BR</th><th>FR</th><th>优先级</th><th>功能标题</th>
              <th>UI 视图</th><th>测试用例</th><th>代码模块</th><th>验证状态</th>
            </tr>
          </thead>
          <tbody id="rtm-body"></tbody>
        </table>
      </div>
    </section>
  </main>
  <script>
    const RTM_DATA = {rtm_rows_json};
    function escHtml(s) {{
      return String(s || '-').replace(/[&<>"']/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]));
    }}
    function renderRtm() {{
      const q = document.getElementById('q').value.trim().toLowerCase();
      const prio = document.getElementById('prio').value;
      const body = document.getElementById('rtm-body');
      const filtered = RTM_DATA.filter(r => {{
        if (prio && (r.priority || '').toUpperCase() !== prio) return false;
        if (!q) return true;
        return Object.values(r).join(' ').toLowerCase().includes(q);
      }});
      if (!filtered.length) {{
        body.innerHTML = '<tr><td colspan="9" style="text-align:center;color:#64748b;">暂无匹配的追溯记录</td></tr>';
        return;
      }}
      body.innerHTML = filtered.map(r => `<tr>
        <td><code>${{escHtml(r.pain_id)}}</code></td>
        <td><code>${{escHtml(r.br_id)}}</code></td>
        <td><code>${{escHtml(r.fr_id)}}</code></td>
        <td>${{escHtml(r.priority)}}</td>
        <td>${{escHtml(r.fr_title)}}</td>
        <td><code>${{escHtml(r.ui_id)}}</code></td>
        <td><code>${{escHtml(r.tc_ids)}}</code></td>
        <td><code>${{escHtml(r.code_module)}}</code></td>
        <td>${{escHtml(r.verification_status)}}</td>
      </tr>`).join('');
    }}
    renderRtm();
  </script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Package project deliverables up to a specified stop stage."
    )
    parser.add_argument("--project", required=True, help="Project slug under projects/")
    parser.add_argument(
        "--up-to",
        choices=STAGE_IDS,
        default=None,
        help="Include deliverables up to this stage (defaults to current_stage in state.json)",
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Output directory for bundle and zip (defaults to projects/<slug>/exports/)",
    )
    parser.add_argument("--no-zip", action="store_true", help="Skip creating .zip archive")
    args = parser.parse_args()

    root_dir = Path(__file__).resolve().parent.parent
    project_dir = root_dir / "projects" / args.project
    state_path = project_dir / "state.json"

    if not state_path.exists():
        sys.exit(f"[ERROR] Project state not found: {state_path}")

    state = json.loads(state_path.read_text(encoding="utf-8"))
    up_to = args.up_to or state["current_stage"]
    up_to_idx = STAGE_IDS.index(up_to)

    exported_at = now_iso()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_base = Path(args.output_dir) if args.output_dir else (project_dir / "exports")
    bundle_name = f"{args.project}_bundle_{up_to}_{stamp}"
    bundle_dir = out_base / bundle_name
    bundle_dir.mkdir(parents=True, exist_ok=True)

    included_files: List[str] = []

    # Copy core metadata files
    for meta_file in ["state.json", "rtm.csv"]:
        src = project_dir / meta_file
        if src.exists():
            included_files.extend(copy_clean(src, bundle_dir / meta_file))

    # Copy stage artifacts up to up_to
    for idx in range(up_to_idx + 1):
        _, _, paths = STAGE_ORDER[idx]
        for rel in paths:
            src = project_dir / rel
            if src.exists():
                included_files.extend(copy_clean(src, bundle_dir / rel))

    included_files = sorted(set(included_files))
    rtm_rows = load_rtm_rows(project_dir / "rtm.csv")
    rtm_stats = compute_rtm_stats(rtm_rows)

    summary_md = render_delivery_summary_md(
        state, up_to, included_files, rtm_rows, rtm_stats, exported_at
    )
    (project_dir / "delivery_summary.md").write_text(summary_md, encoding="utf-8")
    (bundle_dir / "delivery_summary.md").write_text(summary_md, encoding="utf-8")
    if "delivery_summary.md" not in included_files:
        included_files.insert(0, "delivery_summary.md")

    index_html = render_index_html(
        state, up_to, included_files, rtm_rows, rtm_stats, exported_at
    )
    (bundle_dir / "index.html").write_text(index_html, encoding="utf-8")

    zip_path = None
    if not args.no_zip:
        zip_path = out_base / f"{bundle_name}.zip"
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for file_path in sorted(bundle_dir.rglob("*")):
                if file_path.is_file():
                    zf.write(file_path, arcname=str(Path(bundle_name) / file_path.relative_to(bundle_dir)))

    # Record export in state.json
    state["history"].append(
        {
            "timestamp": exported_at,
            "event": "bundle_exported",
            "stage": up_to,
            "detail": f"Exported bundle up to {up_to}: {zip_path.name if zip_path else bundle_dir.name}",
        }
    )
    state["updated_at"] = exported_at
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"[OK] Delivery summary updated: {project_dir / 'delivery_summary.md'}")
    print(f"[OK] Bundle folder created:    {bundle_dir}")
    print(f"[OK] Delivery index HTML:      {bundle_dir / 'index.html'}")
    if zip_path:
        print(f"[OK] Zip archive created:      {zip_path}")
    print(f"     Included files:           {len(included_files)} (up to {up_to})")


if __name__ == "__main__":
    main()
