#!/usr/bin/env python3
"""End-to-end automated regression tests for Harness v2.0 (Domain Packs, Tracks, Import, Impact, Estimate, Dashboard, v1.0 compat)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT_DIR / "scripts"
PROJECTS_DIR = ROOT_DIR / "projects"


def run_cli(script_name: str, *args: str, expect_ok: bool = True) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(SCRIPTS_DIR / script_name), *args]
    res = subprocess.run(cmd, cwd=str(ROOT_DIR), capture_output=True, text=True)
    if expect_ok and res.returncode != 0:
        raise AssertionError(
            f"Command failed ({res.returncode}): {' '.join(cmd)}\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
        )
    return res


class HarnessV2Tests(unittest.TestCase):
    created_slugs: list[str] = []

    def setUp(self) -> None:
        self.created_slugs = []
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="harness_v2_test_"))

    def tearDown(self) -> None:
        for slug in self.created_slugs:
            p = PROJECTS_DIR / slug
            if p.exists():
                shutil.rmtree(p)
        if self.tmp_dir.exists():
            shutil.rmtree(self.tmp_dir)

    def test_01_v1_backward_compatibility(self) -> None:
        """Existing v1.0 manufacturing projects must pass gate_check --stage all cleanly."""
        for existing in ("qms-iqc-workbench", "oem-cop-system"):
            if (PROJECTS_DIR / existing / "state.json").exists():
                res = run_cli("gate_check.py", "--project", existing, "--stage", "all", "--json")
                data = json.loads(res.stdout)
                self.assertTrue(data["passed"], f"{existing} failed gate_check: {data}")
                self.assertEqual(data["pack"], "mfg-b2b")
                self.assertEqual(data["track"], "enterprise")

    def test_02_list_presets(self) -> None:
        res = run_cli("init_project.py", "--list-presets")
        for pack in ("mfg-b2b", "b2b-saas", "ai-native", "indie-mvp"):
            self.assertIn(pack, res.stdout)
        for track in ("lite", "standard", "enterprise"):
            self.assertIn(track, res.stdout)

    def test_03_lite_track_indie_mvp_full_lifecycle(self) -> None:
        """indie-mvp + lite track: 00_intake -> 03_prototype -> 05_app skipping BRD/PRD/TC."""
        slug = "tmp-indie-lite-test"
        self.created_slugs.append(slug)
        run_cli(
            "init_project.py",
            "--slug", slug,
            "--name", "独立开发者发票助手",
            "--pack", "indie-mvp",
            "--track", "lite",
            "--stop-at", "05_app",
        )
        pdir = PROJECTS_DIR / slug
        state = json.loads((pdir / "state.json").read_text(encoding="utf-8"))
        self.assertEqual(state["active_stages"], ["00_intake", "03_prototype", "05_app"])
        self.assertEqual(state["stages"]["01_brd"]["status"], "skipped")
        self.assertEqual(state["stages"]["02_prd"]["status"], "skipped")
        self.assertEqual(state["stages"]["04_testcases"]["status"], "skipped")

        # Fill minimal valid lite intake + rtm
        (pdir / "00_intake.md").write_text(
            "# 独立开发者发票助手\n\n"
            "## 1. 背景与核心价值\n为一人公司解决月度发票散乱、手动汇总报销耗时的核心痛点，拖入 PDF 一秒归档。\n\n"
            "## 2. 目标用户与角色\n独立开发者与自由职业者，在 Web 端快速批量上传发票。\n\n"
            "## 3. 核心痛点与功能\n- PAIN-01: 每月手动整理电子发票耗时 2 小时 -> FR-001 (P0) 拖拽上传并自动解析金额税号\n\n"
            "## 4. MVP 范围边界\n本期仅做 PDF 解析与 CSV 导出，不做复杂多级审批。\n\n"
            "## 5. 技术约束与依赖\n无重型外部依赖，支持本地一键启动。\n\n"
            "## 6. 待确认假设清单\n- Q-01: 默认支持增值税电子普票 [默认假设: PDF文本提取]\n",
            encoding="utf-8",
        )
        (pdir / "rtm.csv").write_text(
            "pain_id,br_id,fr_id,priority,fr_title,ui_id,tc_ids,code_module,verification_status,notes\n"
            "PAIN-01,,FR-001,P0,PDF发票拖拽解析与导出,UI-001,,app/parser.py,Automated-Passed,lite\n",
            encoding="utf-8",
        )

        # Approve 00_intake -> should jump directly to 03_prototype!
        run_cli("gate_check.py", "--project", slug, "--stage", "00_intake", "--update-state")
        res = run_cli(
            "gate_check.py", "--project", slug, "--stage", "00_intake",
            "--record-decision", "approved", "--comment", "Lite intake OK", "--json"
        )
        self.assertEqual(json.loads(res.stdout)["current_stage"], "03_prototype")

        # Create minimal valid prototype and approve -> should jump directly to 05_app!
        (pdir / "03_prototype" / "index.html").write_text(
            "<!DOCTYPE html><html><head><title>Invoice Snap</title></head><body>"
            "<main data-ui='UI-001'><h1>Invoice Snap MVP (UI-001)</h1>"
            "<p>拖拽上传发票 PDF 自动识别抬头、金额、开票日期并导出月度台账。支持空状态示例数据体验。</p>"
            + ("<div>demo item</div>" * 20)
            + "</main></body></html>",
            encoding="utf-8",
        )
        (pdir / "03_prototype" / "README.md").write_text("# Prototype\nCovers UI-001 / FR-001.\n", encoding="utf-8")
        res = run_cli(
            "gate_check.py", "--project", slug, "--stage", "03_prototype",
            "--record-decision", "approved", "--comment", "Proto OK", "--json"
        )
        self.assertEqual(json.loads(res.stdout)["current_stage"], "05_app")

        # Create minimal 05_app artifacts and approve -> completed!
        (pdir / "05_app" / "README.md").write_text("# Invoice Snap\nRun `python3 main.py`.\n", encoding="utf-8")
        (pdir / "05_app" / "WALKTHROUGH.md").write_text(
            "# Walkthrough\nImplemented FR-001 in app/parser.py and verified with automated tests. " * 6,
            encoding="utf-8",
        )
        (pdir / "05_app" / "main.py").write_text("print('ok')\n", encoding="utf-8")
        res = run_cli(
            "gate_check.py", "--project", slug, "--stage", "05_app",
            "--record-decision", "approved", "--comment", "Shipped", "--json"
        )
        self.assertEqual(json.loads(res.stdout)["status"], "completed")

    def test_04_import_mid_pipeline_and_estimate_export(self) -> None:
        """import_project.py from existing PRD -> auto-seed rtm.csv -> start at 03_prototype -> export with estimate."""
        slug = "tmp-saas-import-test"
        self.created_slugs.append(slug)
        sample_prd = self.tmp_dir / "existing_prd.md"
        sample_prd.write_text(
            "# B2B 线索中心 PRD\n\n"
            "## 1. 功能需求\n"
            "- FR-001 P0 多租户线索池与去重导入 (PAIN-01, BR-01)\n"
            "- FR-002 P1 线索自动分配规则与飞书通知 (PAIN-02, BR-02)\n"
            "- FR-003 P2 转化漏斗看板导出 (PAIN-03, BR-02)\n",
            encoding="utf-8",
        )

        run_cli(
            "import_project.py",
            "--slug", slug,
            "--name", "B2B 线索中心",
            "--pack", "b2b-saas",
            "--track", "standard",
            "--from-file", str(sample_prd),
            "--as-stage", "02_prd",
            "--start-at", "03_prototype",
        )
        pdir = PROJECTS_DIR / slug
        state = json.loads((pdir / "state.json").read_text(encoding="utf-8"))
        self.assertEqual(state["current_stage"], "03_prototype")
        self.assertEqual(state["stages"]["02_prd"]["status"], "approved")
        self.assertEqual(state["stages"]["00_intake"]["status"], "skipped")

        rtm_text = (pdir / "rtm.csv").read_text(encoding="utf-8")
        self.assertIn("FR-001", rtm_text)
        self.assertIn("FR-002", rtm_text)
        self.assertIn("FR-003", rtm_text)

        # Export bundle with effort estimate & quotation
        out_dir = self.tmp_dir / "bundle_out"
        run_cli(
            "export_bundle.py",
            "--project", slug,
            "--up-to", "02_prd",
            "--output-dir", str(out_dir),
            "--with-estimate",
            "--day-rate", "2000",
            "--currency", "CNY",
        )
        bundles = [d for d in out_dir.iterdir() if d.is_dir()]
        self.assertEqual(len(bundles), 1)
        bdir = bundles[0]
        self.assertTrue((bdir / "effort_estimate.csv").exists())
        self.assertTrue((bdir / "proposal_outline.md").exists())
        self.assertTrue((bdir / "index.html").exists())
        self.assertIn("CNY", (bdir / "proposal_outline.md").read_text(encoding="utf-8"))

        # Impact analysis + CR generation
        res_imp = run_cli(
            "impact.py",
            "--project", slug,
            "--ids", "FR-001",
            "--create-cr", "增加企微线索同步",
            "--json",
        )
        imp_data = json.loads(res_imp.stdout)
        self.assertEqual(imp_data["impacted_row_count"], 1)
        self.assertIn("FR-001", imp_data["summary"]["frs"])
        self.assertTrue(Path(imp_data["created_cr"]).exists())

    def test_05_dashboard_cli_json_html(self) -> None:
        html_out = self.tmp_dir / "dashboard.html"
        res = run_cli("dashboard.py", "--json", "--html", str(html_out))
        data = json.loads(res.stdout)
        self.assertGreaterEqual(data["count"], 1)
        self.assertTrue(html_out.exists())
        self.assertIn("PM Delivery Harness v2.0", html_out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
