"""End-to-End Automated Test Suite for OEM COP Full-Stack System.

Explicitly maps to FR-001 ~ FR-016 and TC-001 ~ TC-041 against a live HTTP server & isolated SQLite DB.
Run: python3 -m unittest discover -s projects/oem-cop-system/05_app/tests -v
"""

import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent.parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from backend import server  # noqa: E402


class CopE2ETestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_cop.db"
        self.srv = server.CopAppServer(("127.0.0.1", 0), db_path=self.db_path)
        self.port = self.srv.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.thread.start()
        self.tokens = {}

    def tearDown(self) -> None:
        self.srv.shutdown()
        self.srv.server_close()
        self.tmpdir.cleanup()

    def request(self, method: str, path: str, body=None, token: str = None):
        url = self.base_url + path
        data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"}
        if token:
            headers["X-Auth-Token"] = token
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8")
            return e.code, json.loads(raw) if raw else {}

    def login(self, username: str) -> str:
        if username not in self.tokens:
            code, res = self.request("POST", "/api/v1/auth/login", {"username": username, "password": "cop123"})
            self.assertEqual(code, 200)
            self.tokens[username] = res["token"]
        return self.tokens[username]

    # -------------------- FR-001 (TC-001 ~ TC-004) --------------------
    def test_fr001_baselines_tc001_to_tc004(self) -> None:
        """FR-001 | TC-001, TC-002, TC-003, TC-004: Baseline publish, RULE-001/002, EX-08, RBAC/Secret masking."""
        t_r1 = self.login("reg_admin")
        t_r5 = self.login("ga_operator")

        # TC-004: Non-R1 cannot see SECRET baseline and cannot create baseline (403)
        code, r5_list = self.request("GET", "/api/v1/baselines/models", token=t_r5)
        self.assertEqual(code, 200)
        self.assertFalse(any(b["confidential_level"] == "SECRET" for b in r5_list["baselines"]))

        code, r1_list = self.request("GET", "/api/v1/baselines/models", token=t_r1)
        self.assertTrue(any(b["confidential_level"] == "SECRET" for b in r1_list["baselines"]))

        code, err = self.request("POST", "/api/v1/baselines/models", {
            "announcement_model": "X1", "announcement_batch": "B1", "config_code": "C1",
            "model_name": "Test", "powertrain_type": "BEV", "battery_spec": "100kWh"
        }, token=t_r5)
        self.assertEqual(code, 403)

        # TC-002: RULE-002 PHEV missing env_disclosure_no -> 422; missing battery_spec -> 422
        code, err = self.request("POST", "/api/v1/baselines/models", {
            "announcement_model": "CQ7000PHEV09", "announcement_batch": "第389批", "config_code": "CFG-PHEV-9",
            "model_name": "领航S7", "powertrain_type": "PHEV", "battery_spec": "36kWh LFP"
        }, token=t_r1)
        self.assertEqual(code, 422)
        self.assertEqual(err["error"], "RULE_002_ENV_REQUIRED")

        # TC-001: Valid PHEV baseline creation -> 200
        code, res = self.request("POST", "/api/v1/baselines/models", {
            "announcement_model": "CQ7000PHEV09", "announcement_batch": "第389批", "config_code": "CFG-PHEV-9",
            "model_name": "领航S7", "powertrain_type": "PHEV",
            "env_disclosure_no": "CN ZG G6 H2 99990001", "battery_spec": "36kWh LFP"
        }, token=t_r1)
        self.assertEqual(code, 200)
        self.assertEqual(res["status"], "Published")

        # TC-002: RULE-001 duplicate -> 409
        code, err = self.request("POST", "/api/v1/baselines/models", {
            "announcement_model": "CQ7000PHEV09", "announcement_batch": "第389批", "config_code": "CFG-PHEV-9",
            "model_name": "领航S7", "powertrain_type": "PHEV",
            "env_disclosure_no": "CN ZG G6 H2 99990001", "battery_spec": "36kWh LFP"
        }, token=t_r1)
        self.assertEqual(code, 409)

        # TC-003: EX-08 referenced baseline reverse blocked -> 422
        code, err = self.request("POST", "/api/v1/baselines/models/BL-001/reverse", {}, token=t_r1)
        self.assertEqual(code, 422)
        self.assertEqual(err["error"], "EX_08_REFERENCED_BASELINE")

    # -------------------- FR-002 (TC-005 ~ TC-007) --------------------
    def test_fr002_ccc_and_whitelist_tc005_to_tc007(self) -> None:
        """FR-002 | TC-005, TC-006, TC-007: 3C cert suspend cascade (RULE-003/EX-04), WMS freeze, expiry scan."""
        t_r1 = self.login("reg_admin")
        t_grp = self.login("grp_director")

        # TC-005: Read certs, whitelists, ECU baselines
        code, data = self.request("GET", "/api/v1/ccc-certificates", token=t_r1)
        self.assertEqual(code, 200)
        self.assertGreaterEqual(len(data["certificates"]), 5)
        self.assertGreaterEqual(len(data["ecu_baselines"]), 5)

        # TC-007: Expiry scan
        code, scan = self.request("POST", "/api/v1/ccc-certificates/scan-expiry", {}, token=t_r1)
        self.assertEqual(code, 200)
        self.assertGreaterEqual(scan["ORANGE_30D"], 1)
        self.assertGreaterEqual(scan["YELLOW_60D"], 1)

        # TC-006: Suspend seatbelt cert -> auto invalidate whitelists & dispatch WMS freeze
        code, res = self.request("PATCH", "/api/v1/ccc-certificates/2024011104610011/status", {
            "cert_status": "Suspended", "reason": "CQC飞检暂停"
        }, token=t_r1)
        self.assertEqual(code, 200)
        self.assertEqual(res["impacted_whitelists"], 2)
        self.assertGreaterEqual(res["wms_freeze_dispatched"], 1)

        code, audit = self.request("GET", "/api/v1/audit/logs", token=t_grp)
        self.assertTrue(any(w["part_no"] == "SBT-FR-88201" for w in audit["wms_freeze_queue"]))

    # -------------------- FR-003 & FR-004 (TC-008 ~ TC-013) --------------------
    def test_fr003_fr004_ecn_lifecycle_tc008_to_tc013(self) -> None:
        """FR-003, FR-004 | TC-008 ~ TC-013: Auto exempt, controlled intercept, SoD 403, RULE-007 422, breakpoint & rollback."""
        t_r1 = self.login("reg_admin")
        t_r2 = self.login("bom_eng")

        # TC-008: Non-controlled part -> Exempted immediately (RULE-005)
        code, ex = self.request("POST", "/api/v1/ecn-reviews/inbound", {
            "source_ecn_no": "PLM-TEST-NONCTRL-01", "title": "地毯卡扣变更",
            "affected_config": "CFG-EV-610MAX", "old_part": "CLIP-01", "new_part": "CLIP-02",
            "initiator_id": "u_r2", "initiator_name": "李浩然(研究院)"
        }, token=t_r2)
        self.assertEqual(code, 200)
        self.assertEqual(ex["status"], "Exempted")

        # TC-009: Controlled glass part -> PendingAssessment
        code, ctrl = self.request("POST", "/api/v1/ecn-reviews/inbound", {
            "source_ecn_no": "PLM-TEST-CTRL-01", "title": "前挡风玻璃二供切换",
            "affected_config": "CFG-ICE-20T", "old_part": "GLS-FW-51002", "new_part": "GLS-FW-51002-B",
            "new_supplier_code": "S052", "initiator_id": "u_r2", "initiator_name": "李浩然(研究院)"
        }, token=t_r2)
        self.assertEqual(code, 200)
        self.assertEqual(ctrl["status"], "PendingAssessment")
        rev_no = ctrl["review_no"]

        # TC-010: SoD violation — R2 initiator tries to self-approve -> 403
        code, err = self.request("POST", f"/api/v1/ecn-reviews/{rev_no}/assess", {"decision": "NO_IMPACT"}, token=t_r2)
        self.assertEqual(code, 403)
        self.assertEqual(err["error"], "RULE_006_SOD_VIOLATION")

        # R1 assesses as NEED_FILING -> FilingInProgress
        code, res = self.request("POST", f"/api/v1/ecn-reviews/{rev_no}/assess", {"decision": "NEED_FILING"}, token=t_r1)
        self.assertEqual(code, 200)
        self.assertEqual(res["status"], "FilingInProgress")

        # TC-011: RULE-007 premature release without filing doc -> 422
        code, err = self.request("POST", f"/api/v1/ecn-reviews/{rev_no}/release-breakpoint", {
            "breakpoint_type": "BY_VIN", "breakpoint_value": "LSVCA2A1XR2000106", "esign_token": "SIGN-1"
        }, token=t_r1)
        self.assertEqual(code, 422)
        self.assertEqual(err["error"], "RULE_007_FILING_INCOMPLETE")

        # TC-012: Upload official filing approval -> release BY_VIN breakpoint -> ActiveInMES
        code, _ = self.request("POST", f"/api/v1/ecn-reviews/{rev_no}/filing", {"approval_doc_no": "CQC-EXT-2026-9988"}, token=t_r1)
        self.assertEqual(code, 200)
        code, rel = self.request("POST", f"/api/v1/ecn-reviews/{rev_no}/release-breakpoint", {
            "breakpoint_type": "BY_VIN", "breakpoint_value": "LSVCA2A1XR2000106", "esign_token": "SIGN-1"
        }, token=t_r1)
        self.assertEqual(code, 200)
        self.assertEqual(rel["status"], "ActiveInMES")

        # TC-013: EX-02 Emergency breakpoint rollback
        code, rb = self.request("POST", f"/api/v1/ecn-reviews/{rev_no}/rollback", {}, token=t_r1)
        self.assertEqual(code, 200)
        self.assertEqual(rb["status"], "RolledBack")

    # -------------------- FR-005, FR-006, FR-007 (TC-014 ~ TC-021) --------------------
    def test_fr005_to_fr007_workshop_tc014_to_tc021(self) -> None:
        """FR-005, FR-006, FR-007 | TC-014 ~ TC-021: Scan PASS/BLOCK, SN 409, idempotency, offline flag, ECU CVN, line-off RBAC."""
        t_r5 = self.login("ga_operator")
        t_r3 = self.login("qm_director")
        t_r1 = self.login("reg_admin")

        # TC-014 & TC-016 (Idempotency): Valid battery scan PASS + replay same scan_seq
        scan_body = {
            "vin": "LSVCA2A10R2000101", "station_code": "GA-L1-ST08",
            "part_no": "BAT-768-LFP01", "supplier_code": "S001",
            "part_barcode": "001PE24000001A6120988881", "scan_seq": "SEQ-9001"
        }
        code, res1 = self.request("POST", "/api/v1/workshop/part-verify", scan_body, token=t_r5)
        self.assertEqual(code, 200)
        self.assertEqual(res1["result"], "PASS")

        code, res2 = self.request("POST", "/api/v1/workshop/part-verify", scan_body, token=t_r5)
        self.assertEqual(code, 200)
        self.assertTrue(res2.get("idempotent_replay"))

        # TC-016 (RULE-009): Cross-vehicle SN reuse -> 409 Conflict
        code, err = self.request("POST", "/api/v1/workshop/part-verify", {
            "vin": "LSVCA2A10R2000101", "station_code": "GA-L1-ST08",
            "part_no": "BAT-768-LFP01", "supplier_code": "S001",
            "part_barcode": "001PE24000001A6120600201", "scan_seq": "SEQ-9002"
        }, token=t_r5)
        self.assertEqual(code, 409)
        self.assertEqual(err["error"], "RULE_009_SN_REUSE")

        # TC-015: Wrong mixed-line part -> BLOCK; suspended 3C cert -> BLOCK
        code, blk = self.request("POST", "/api/v1/workshop/part-verify", {
            "vin": "LSVCA2A10R2000101", "station_code": "GA-L1-ST08",
            "part_no": "CAT-G6B-3301A", "supplier_code": "S021",
            "part_barcode": "CAT-WRONG-001", "scan_seq": "SEQ-9003"
        }, token=t_r5)
        self.assertEqual(code, 200)
        self.assertEqual(blk["result"], "BLOCK")

        # TC-017: Offline capture flag recorded cleanly
        code, off = self.request("POST", "/api/v1/workshop/part-verify", {
            "vin": "LSVCA2A10R2000101", "station_code": "GA-L1-ST08",
            "part_no": "BAT-768-LFP01", "supplier_code": "S001",
            "part_barcode": "001PE24000001A6120988882", "scan_seq": "SEQ-9004",
            "is_offline_capture": True
        }, token=t_r5)
        self.assertEqual(code, 200)
        self.assertTrue(off["is_offline_capture"])

        # TC-019: ECU missing mandatory controller -> 422; mismatched CVN -> BLOCK
        code, err = self.request("POST", "/api/v1/workshop/ecu-verify", {
            "vin": "LSVCA2A10R2000101", "ecu_list": [{"ecu_code": "VCU", "cvn": "9F4A2B1C"}]
        }, token=t_r5)
        self.assertEqual(code, 422)
        self.assertEqual(err["error"], "RULE_011_MISSING_ECU")

        code, blk = self.request("POST", "/api/v1/workshop/ecu-verify", {
            "vin": "LSVCA2A10R2000101",
            "ecu_list": [{"ecu_code": "VCU", "cvn": "BAD00000"}, {"ecu_code": "BMS", "cvn": "7C8D1E04"}]
        }, token=t_r5)
        self.assertEqual(code, 200)
        self.assertEqual(blk["result"], "BLOCK")

        # TC-018: ECU all match -> PASS
        code, ok = self.request("POST", "/api/v1/workshop/ecu-verify", {
            "vin": "LSVCA2A10R2000101",
            "ecu_list": [{"ecu_code": "VCU", "cvn": "9F4A2B1C"}, {"ecu_code": "BMS", "cvn": "7C8D1E04"}]
        }, token=t_r5)
        self.assertEqual(code, 200)
        self.assertEqual(ok["result"], "PASS")

        # TC-021: R5 operator cannot authorize controlled line-off -> 403
        code, err = self.request("POST", "/api/v1/workshop/controlled-lineoff", {
            "vin": "LSVCA2A10R2000101", "esign_token": "FAKE"
        }, token=t_r5)
        self.assertEqual(code, 403)

        # TC-020: R3 authorizes controlled line-off -> auto Held + lock
        code, lo = self.request("POST", "/api/v1/workshop/controlled-lineoff", {
            "vin": "LSVCA2A10R2000101", "esign_token": "QM-SIGN-01", "rework_zone": "返修R-02"
        }, token=t_r3)
        self.assertEqual(code, 200)
        self.assertEqual(lo["cop_status"], "Held")
        self.assertEqual(lo["active_hold_count"], 1)

        # Verify cert suspend blocks scan on SBT-FR-88201
        self.request("PATCH", "/api/v1/ccc-certificates/2024011104610011/status", {"cert_status": "Suspended"}, token=t_r1)
        code, blk2 = self.request("POST", "/api/v1/workshop/part-verify", {
            "vin": "LSVCA2A10R2000101", "station_code": "GA-L1-ST12",
            "part_no": "SBT-FR-88201", "supplier_code": "S012",
            "part_barcode": "SBT-NEW-BLOCK-01", "scan_seq": "SEQ-9005"
        }, token=t_r5)
        self.assertEqual(code, 200)
        self.assertEqual(blk2["reason_code"], "INVALID_3C_CERT")

    # -------------------- FR-008 & FR-009 (TC-022 ~ TC-026) --------------------
    def test_fr008_fr009_eol_and_rework_tc022_to_tc026(self) -> None:
        """FR-008, FR-009 | TC-022 ~ TC-026: EOL PASS, RULE-013 photo required, offline sync, Hold & rework lineage."""
        t_r6 = self.login("eol_insp")
        t_r3 = self.login("qm_director")

        # TC-023: FAIL without photo -> 422 RULE-013
        code, err = self.request("POST", "/api/v1/eol/inspections/submit", {
            "vin": "LSVCA2A1XR2000106",
            "items": [{"item_code": "CHK-03", "name": "大灯3C标识", "result": "FAIL", "defect_code": "DEF-3C", "photos": []}]
        }, token=t_r6)
        self.assertEqual(code, 422)
        self.assertEqual(err["error"], "RULE_013_PHOTO_REQUIRED")

        # TC-025: FAIL with watermark photo -> auto HOLD lock
        code, fail_res = self.request("POST", "/api/v1/eol/inspections/submit", {
            "vin": "LSVCA2A1XR2000106",
            "items": [{"item_code": "CHK-03", "name": "大灯3C标识", "result": "FAIL", "defect_code": "DEF-3C", "photos": ["wm_01.jpg"]}]
        }, token=t_r6)
        self.assertEqual(code, 200)
        self.assertIsNotNone(fail_res["hold_lock_id"])

        # TC-024 & TC-022: Offline capture PASS submission preserves offline flag & captured_at
        code, pass_res = self.request("POST", "/api/v1/eol/inspections/submit", {
            "vin": "LSVCA2A10R2000101", "is_offline_capture": True, "captured_at": "2026-12-09 18:10:00",
            "items": [{"item_code": "CHK-01", "name": "整车铭牌", "result": "PASS", "photos": ["wm_02.jpg"]}]
        }, token=t_r6)
        self.assertEqual(code, 200)
        self.assertTrue(pass_res["is_offline_capture"])

        # TC-026: Unlock seeded HOLD-20261209-01 on LSVCA2A16R2000104 -> preserves REPLACED + ACTIVE lineage (RULE-015)
        code, unl = self.request("POST", "/api/v1/eol/holds/HOLD-20261209-01/unlock", {
            "new_part_barcode": "LMP-S033-20261209-NEW04",
            "rework_verify_photos": ["rework_ok.jpg"]
        }, token=t_r3)
        self.assertEqual(code, 200)
        self.assertEqual(unl["remaining_hold_count"], 0)
        self.assertEqual(unl["cop_status"], "EOLPassed")

        code, dos = self.request("GET", "/api/v1/audit/vin-dossier/LSVCA2A16R2000104/export", token=t_r3)
        lamp_traces = [p for p in dos["part_lineage"] if p["part_no"] == "LMP-HL-90210"]
        statuses = {p["install_status"] for p in lamp_traces}
        self.assertEqual(statuses, {"REPLACED", "ACTIVE"})

    # -------------------- FR-010 & FR-011 (TC-027 ~ TC-032) --------------------
    def test_fr010_fr011_cert_gate_tc027_to_tc032(self) -> None:
        """FR-010, FR-011 | TC-027 ~ TC-032: 4-gate PASS/BLOCK, token revocation, redline 403, director special release, void reprint."""
        t_r7 = self.login("cert_clerk")
        t_r3 = self.login("qm_director")
        t_r1 = self.login("reg_admin")

        # TC-027 & TC-028: Batch verify green vehicle + redline ECU vehicle
        code, res = self.request("POST", "/api/v1/cert-gate/verify", {
            "vins": ["LSVCA2A10R2000101", "LSVCA2A12R2000102"]
        }, token=t_r7)
        self.assertEqual(code, 200)
        by_vin = {r["vin"]: r for r in res["results"]}
        self.assertEqual(by_vin["LSVCA2A10R2000101"]["gate_result"], "PASS")
        self.assertEqual(by_vin["LSVCA2A12R2000102"]["gate_result"], "REDLINE_BLOCK")
        token_101 = by_vin["LSVCA2A10R2000101"]["gate_token"]

        # TC-029: RULE-016 token revoked immediately if cert suspended before print
        self.request("PATCH", "/api/v1/ccc-certificates/2024011104610011/status", {"cert_status": "Suspended"}, token=t_r1)
        code, err = self.request("POST", "/api/v1/cert-gate/confirm-print", {
            "vin": "LSVCA2A10R2000101", "gate_token": token_101
        }, token=t_r7)
        self.assertEqual(code, 422)
        self.assertEqual(err["error"], "RULE_016_TOKEN_INVALID")

        # Restore cert -> re-verify -> confirm print PASS
        self.request("PATCH", "/api/v1/ccc-certificates/2024011104610011/status", {"cert_status": "Valid"}, token=t_r1)
        code, res2 = self.request("POST", "/api/v1/cert-gate/verify", {"vins": ["LSVCA2A10R2000101"]}, token=t_r7)
        code, printed = self.request("POST", "/api/v1/cert-gate/confirm-print", {
            "vin": "LSVCA2A10R2000101", "gate_token": res2["results"][0]["gate_token"]
        }, token=t_r7)
        self.assertEqual(code, 200)
        self.assertEqual(printed["cop_status"], "CertReleased")

        # TC-030: RULE-017/018 Even R3 Director CANNOT special-release redline ECU mismatch -> 403
        code, err = self.request("POST", "/api/v1/cert-gate/special-release", {
            "vin": "LSVCA2A12R2000102", "reason": "月底冲量强行放行", "director_esign_token": "DIR-SIGN"
        }, token=t_r3)
        self.assertEqual(code, 403)
        self.assertEqual(err["error"], "RULE_017_REDLINE_FORBIDDEN")

        # TC-031: Non-redline LSVCA2A14R2000103: R7 forbidden (403), R3 Director allowed (200)
        code, _ = self.request("POST", "/api/v1/cert-gate/special-release", {
            "vin": "LSVCA2A14R2000103", "reason": "辅贴核实", "director_esign_token": "SIGN"
        }, token=t_r7)
        self.assertEqual(code, 403)
        code, sr = self.request("POST", "/api/v1/cert-gate/special-release", {
            "vin": "LSVCA2A14R2000103", "reason": "辅贴核实实物齐全", "director_esign_token": "DIR-SIGN"
        }, token=t_r3)
        self.assertEqual(code, 200)
        self.assertEqual(sr["special_release_count"], 1)

        # TC-032: EX-03 Void & reprint red-flush on LSVCA2A18R2000105
        code, vd = self.request("POST", "/api/v1/cert-gate/void-reprint", {
            "vin": "LSVCA2A18R2000105", "void_reason": "打印机卡纸", "void_photo_url": "cut_corner.jpg"
        }, token=t_r7)
        self.assertEqual(code, 200)
        self.assertEqual(vd["cop_status"], "CertVoided")

    # -------------------- FR-012 ~ FR-016 (TC-033 ~ TC-041) --------------------
    def test_fr012_to_fr016_coptest_containment_8d_dossier_tc033_to_tc041(self) -> None:
        """FR-012 ~ FR-016 | TC-033 ~ TC-041: COP plan idempotency, 85% warn & FAIL, reverse trace, multi-lock, 8D close, plant isolation & SHA-256 dossier."""
        t_r4 = self.login("cop_eng")
        t_r8 = self.login("lab_sqe")
        t_r3 = self.login("qm_director")
        t_p02 = self.login("p02_qm")

        # TC-033 & TC-034: Generate COP test plan + idempotent duplicate prevention
        code, p1 = self.request("POST", "/api/v1/cop-tests/plans/generate", {"period_month": "2027-01"}, token=t_r4)
        self.assertEqual(code, 200)
        self.assertTrue(p1["created"])
        code, p2 = self.request("POST", "/api/v1/cop-tests/plans/generate", {"period_month": "2027-01"}, token=t_r4)
        self.assertEqual(code, 200)
        self.assertTrue(p2["idempotent"])

        # TC-036 (RULE-020): Missing PDF report -> 422
        code, err = self.request("POST", "/api/v1/cop-tests/tasks/COP-TEST-202612-001/results", {
            "measured_val": 31.2, "report_pdf_url": ""
        }, token=t_r8)
        self.assertEqual(code, 422)
        self.assertEqual(err["error"], "RULE_020_REPORT_REQUIRED")

        # TC-035: 31.2 / 35.0 = 89.1% >= 85% -> WARNING_MARGIN
        code, w = self.request("POST", "/api/v1/cop-tests/tasks/COP-TEST-202612-001/results", {
            "measured_val": 31.2, "report_pdf_url": "/reports/001.pdf"
        }, token=t_r8)
        self.assertEqual(code, 200)
        self.assertEqual(w["judge"], "WARNING_MARGIN")

        # TC-036: 37.5 / 35.0 = 107.1% > 100% -> FAIL & trigger_containment
        code, f = self.request("POST", "/api/v1/cop-tests/tasks/COP-TEST-202612-001/results", {
            "measured_val": 37.5, "report_pdf_url": "/reports/001_fail.pdf"
        }, token=t_r8)
        self.assertEqual(code, 200)
        self.assertEqual(f["judge"], "FAIL")
        self.assertTrue(f["trigger_containment"])

        # TC-037 & TC-038: Reverse trace on LOT-XY-261206 (hits LSVCA2A16R2000104 which already has 1 Hold lock!)
        code, tr = self.request("POST", "/api/v1/containment/trace-and-hold", {
            "keyword": "LOT-XY-261206", "execute_hold": True
        }, token=t_r4)
        self.assertEqual(code, 200)
        self.assertGreaterEqual(tr["total_matched"], 2)
        self.assertIsNotNone(tr["containment_no"])

        # EX-10: Unlock ONLY the original lock HOLD-20261209-01 on LSVCA2A16R2000104 -> remaining_hold_count MUST be 1 (still Held!)
        code, partial = self.request("POST", "/api/v1/eol/holds/HOLD-20261209-01/unlock", {
            "rework_verify_photos": ["ok.jpg"]
        }, token=t_r3)
        self.assertEqual(code, 200)
        self.assertEqual(partial["remaining_hold_count"], 1)
        self.assertEqual(partial["cop_status"], "Held")

        # TC-039: RULE-022 Attempt to close 8D while held VINs remain -> 422
        code, err = self.request("POST", "/api/v1/containment/COP-8D-20261209-001/8d", {
            "action": "CLOSE", "D4": "打标机焦距偏移", "D6": "连续抽检30件合格"
        }, token=t_r3)
        self.assertEqual(code, 422)
        self.assertEqual(err["error"], "RULE_022_HELD_VINS_REMAIN")

        # TC-040: Unlock remaining batch lock on LSVCA2A16R2000104 -> close COP-8D-20261209-001 -> Closed!
        code, vlist = self.request("GET", "/api/v1/vehicles", token=t_r3)
        v104 = [v for v in vlist["vehicles"] if v["vin"] == "LSVCA2A16R2000104"][0]
        open_locks = [l["lock_id"] for l in v104["hold_locks"] if l["status"] == "OPEN"]
        for lid in open_locks:
            code, _ = self.request("POST", f"/api/v1/eol/holds/{lid}/unlock", {"rework_verify_photos": ["ok2.jpg"]}, token=t_r3)
            self.assertEqual(code, 200)

        code, closed = self.request("POST", "/api/v1/containment/COP-8D-20261209-001/8d", {
            "action": "CLOSE", "D4": "打标机焦距偏移", "D6": "连续抽检30件合格"
        }, token=t_r3)
        self.assertEqual(code, 200)
        self.assertEqual(closed["status"], "Closed")

        # TC-041: RULE-024 Plant isolation (P01 user blocked from P02 VIN -> 403) + RULE-023 SHA-256 dossier export
        code, err = self.request("GET", "/api/v1/audit/vin-dossier/LSVCB9B11R2000201/export", token=t_r3)
        self.assertEqual(code, 403)
        self.assertEqual(err["error"], "FORBIDDEN_PLANT_ISOLATION")

        code, dos_p02 = self.request("GET", "/api/v1/audit/vin-dossier/LSVCB9B11R2000201/export", token=t_p02)
        self.assertEqual(code, 200)
        self.assertTrue(dos_p02["integrity_sha256"].startswith("sha256:"))
        self.assertIn("baseline", dos_p02)
        self.assertIn("part_lineage", dos_p02)


if __name__ == "__main__":
    unittest.main()
