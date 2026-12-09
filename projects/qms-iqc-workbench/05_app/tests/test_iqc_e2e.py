"""End-to-end automated integration test suite covering TC-001 through TC-020 (FR-001 ~ FR-008)."""

import json
import sqlite3
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

APP_DIR = Path(__file__).resolve().parent.parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from db import get_conn
from server import create_server


class TestIQCWorkbenchE2E(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_iqc.db"
        self.server = create_server("127.0.0.1", 0, self.db_path, verbose=False)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmpdir.cleanup()

    def req(self, method: str, path: str, user_id: str = "qm_li", body=None, headers=None):
        url = f"http://127.0.0.1:{self.port}{path}"
        hdrs = {"X-User-Id": user_id, "X-Terminal-Id": "TEST-TERM"}
        if headers:
            hdrs.update(headers)
        data = None
        if body is not None:
            hdrs["Content-Type"] = "application/json"
            data = json.dumps(body).encode("utf-8")
        r = Request(url, data=data, headers=hdrs, method=method)
        try:
            with urlopen(r) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8"))

    def test_TC001_and_TC002_receipt_scan_and_idempotency(self):
        """TC-001 & TC-002 (FR-001, RULE-001, RULE-002): Receipt scan locks lot; duplicate blocked with 409."""
        code, res = self.req(
            "POST", "/api/v1/iqc/receipts/scan", user_id="wh_wang",
            body={"erp_receipt_no": "REC-TEST-001", "erp_line_no": 1, "material_code": "MAT-ST-235B", "received_qty": 500, "unit_price": 48.5}
        )
        self.assertEqual(code, 200)
        order = res["order"]
        self.assertEqual(order["status"], "PENDING_INSPECTION")
        self.assertTrue(order["is_stock_locked"])
        self.assertIsNone(order["unit_price"])  # masked for warehouse

        # TC-002: Duplicate receipt line returns 409 Conflict
        code2, res2 = self.req(
            "POST", "/api/v1/iqc/receipts/scan", user_id="wh_wang",
            body={"erp_receipt_no": "REC-TEST-001", "erp_line_no": 1, "material_code": "MAT-ST-235B", "received_qty": 500}
        )
        self.assertEqual(code2, 409)
        self.assertEqual(res2["error"], "DUPLICATE_RECEIPT")

    def test_TC003_sensitive_unit_price_masking(self):
        """TC-003 (FR-001): unit_price masked for inspector & warehouse, visible for qm."""
        _, r_ins = self.req("GET", "/api/v1/iqc/orders/LOT-20261209-0001", user_id="iqc_zhang")
        _, r_wh = self.req("GET", "/api/v1/iqc/orders/LOT-20261209-0001", user_id="wh_wang")
        _, r_qm = self.req("GET", "/api/v1/iqc/orders/LOT-20261209-0001", user_id="qm_li")
        self.assertIsNone(r_ins["order"]["unit_price"])
        self.assertIsNone(r_wh["order"]["unit_price"])
        self.assertEqual(r_qm["order"]["unit_price"], 48.5)

    def test_TC004_and_TC005_stockin_check_allow_and_block(self):
        """TC-004 & TC-005 (FR-002, RULE-003): PASSED allowed & posted; locked lot blocked with 422."""
        # TC-005: PENDING_INSPECTION & MRB_REVIEWING blocked
        c1, r1 = self.req("POST", "/api/v1/iqc/lots/LOT-20261209-0001/stockin-check", user_id="wh_wang", body={"confirm_post": True})
        self.assertEqual(c1, 422)
        self.assertEqual(r1["error"], "STOCKIN_BLOCKED")

        # TC-004: PASSED allowed and marks erp_stockin_posted=True
        c2, r2 = self.req("POST", "/api/v1/iqc/lots/LOT-20261209-0003/stockin-check", user_id="wh_wang", body={"confirm_post": True, "bin_code": "A-01-01"})
        self.assertEqual(c2, 200)
        self.assertTrue(r2["allowed"])
        self.assertTrue(r2["order"]["erp_stockin_posted"])

    def test_TC006_and_TC007_sip_versioning_and_boundaries(self):
        """TC-006 & TC-007 (FR-003, RULE-004): SIP snapshot isolation & LSL>USL / qty<=0 validation."""
        # TC-007: LSL > USL blocked
        c_bad, _ = self.req("POST", "/api/v1/sips/publish", user_id="sqe_zhao", body={
            "material_code": "MAT-ST-235B",
            "items": [{"code": "DIM-01", "name": "厚度", "type": "QUANTITATIVE", "defect_class": "MA", "lsl": 1.60, "usl": 1.50}]
        })
        self.assertEqual(c_bad, 422)
        c_qty, _ = self.req("POST", "/api/v1/iqc/receipts/scan", user_id="wh_wang", body={
            "erp_receipt_no": "REC-ZERO", "material_code": "MAT-ST-235B", "received_qty": 0
        })
        self.assertEqual(c_qty, 422)

        # TC-006: Publish V1.3, new order gets V1.3 while old LOT-20261209-0001 keeps V1.2
        c_pub, pub = self.req("POST", "/api/v1/sips/publish", user_id="sqe_zhao", body={"material_code": "MAT-ST-235B"})
        self.assertEqual(c_pub, 200)
        self.assertEqual(pub["sip"]["version"], "V1.3")

        _, new_o = self.req("POST", "/api/v1/iqc/receipts/scan", user_id="wh_wang", body={
            "erp_receipt_no": "REC-AFTER-SIP", "material_code": "MAT-ST-235B", "received_qty": 200
        })
        _, old_o = self.req("GET", "/api/v1/iqc/orders/LOT-20261209-0001", user_id="sqe_zhao")
        self.assertEqual(new_o["order"]["sip_version"], "V1.3")
        self.assertEqual(old_o["order"]["sip_version"], "V1.2")

    def test_TC008_TC009_TC010_TC011_inspection_aql_idempotency_offline(self):
        """TC-008 ~ TC-011 (FR-004, RULE-005, RULE-006, EX-05): AQL pass, out-of-spec block, idempotency, offline entry."""
        # TC-009: Out-of-spec cannot be forced PASSED (RULE-005)
        c_blk, r_blk = self.req("POST", "/api/v1/iqc/orders/IQC-20261209-0001/submit", user_id="iqc_zhang", body={
            "items": [{"code": "DIM-01", "measured": 1.68}],
            "intended_status": "PASSED",
            "photos": []
        })
        self.assertEqual(c_blk, 422)
        self.assertEqual(r_blk["error"], "RULE_005_AQL_REJECT")

        # TC-009b: Rejection requires photo
        c_nophoto, r_np = self.req("POST", "/api/v1/iqc/orders/IQC-20261209-0001/submit", user_id="iqc_zhang", body={
            "items": [{"code": "DIM-01", "measured": 1.68}],
            "intended_status": "HOLD_REJECTED",
            "photos": []
        })
        self.assertEqual(c_nophoto, 422)
        self.assertEqual(r_np["error"], "PHOTO_REQUIRED")

        # TC-008 + TC-010 + TC-011: Valid submission with Idempotency-Key & offline flag
        idem = "IDEM-KEY-TC010"
        c_ok, r_ok = self.req(
            "POST", "/api/v1/iqc/orders/IQC-20261209-0001/submit", user_id="iqc_zhang",
            body={
                "items": [{"code": "DIM-01", "measured": 1.50}, {"code": "DIM-02", "measured": 1200.0}, {"code": "APP-01", "defect_qty": 0}, {"code": "DOC-01", "defect_qty": 0}],
                "intended_status": "PASSED",
                "is_offline_entry": True,
                "client_inspected_at": "2026-12-09T10:05:00+08:00"
            },
            headers={"Idempotency-Key": idem}
        )
        self.assertEqual(c_ok, 200)
        self.assertEqual(r_ok["order"]["status"], "PASSED")
        self.assertFalse(r_ok["order"]["is_stock_locked"])
        self.assertTrue(r_ok["order"]["is_offline_entry"])
        self.assertFalse(r_ok["idempotent_replay"])

        # Replay with same Idempotency-Key returns cached response without error/duplication
        c_rep, r_rep = self.req(
            "POST", "/api/v1/iqc/orders/IQC-20261209-0001/submit", user_id="iqc_zhang",
            body={"items": [], "intended_status": "PASSED"},
            headers={"Idempotency-Key": idem}
        )
        self.assertEqual(c_rep, 200)
        self.assertTrue(r_rep["idempotent_replay"])

    def test_TC012_TC013_TC014_mrb_sod_countersign_concession(self):
        """TC-012 ~ TC-014 (FR-005, RULE-007): SoD blocks inspector, missing countersign blocked, full countersign succeeds."""
        # TC-013: Original inspector iqc_zhang blocked by SoD (403)
        c_sod, r_sod = self.req("POST", "/api/v1/mrb/MRB-20261209-001/decide", user_id="iqc_zhang", body={"decision": "MRB_CONCESSION"})
        self.assertEqual(c_sod, 403)
        self.assertEqual(r_sod["error"], "SOD_VIOLATION")

        # TC-014: Missing production countersign blocks concession (422)
        c_miss, r_miss = self.req("POST", "/api/v1/mrb/MRB-20261209-001/decide", user_id="qm_li", body={"decision": "MRB_CONCESSION"})
        self.assertEqual(c_miss, 422)
        self.assertEqual(r_miss["error"], "MISSING_COUNTERSIGN")

        # TC-012: Production countersigns -> QM approves concession -> lot unlocked
        c_sign, _ = self.req("POST", "/api/v1/mrb/MRB-20261209-001/sign", user_id="mrb_prod", body={"dept": "prod", "opinion": "产线可隔离使用"})
        self.assertEqual(c_sign, 200)
        c_dec, r_dec = self.req("POST", "/api/v1/mrb/MRB-20261209-001/decide", user_id="qm_li", body={"decision": "MRB_CONCESSION", "concession_scope": "限本批次精加工使用"})
        self.assertEqual(c_dec, 200)
        self.assertEqual(r_dec["order"]["status"], "MRB_CONCESSION")
        self.assertFalse(r_dec["order"]["is_stock_locked"])

    def test_TC015_mrb_lot_split_conservation_and_lineage(self):
        """TC-015 (FR-005, EX-01): Lot split rejects mismatched sum, succeeds with conservation and parent_lot_no."""
        c_bad, r_bad = self.req("POST", "/api/v1/mrb/MRB-20261209-001/decide", user_id="qm_li", body={
            "decision": "SORTING_REWORK", "recheck_qty": 250, "return_qty": 40
        })
        self.assertEqual(c_bad, 422)
        self.assertEqual(r_bad["error"], "SPLIT_QTY_MISMATCH")

        c_ok, r_ok = self.req("POST", "/api/v1/mrb/MRB-20261209-001/decide", user_id="qm_li", body={
            "decision": "SORTING_REWORK", "recheck_qty": 260, "return_qty": 40
        })
        self.assertEqual(c_ok, 200)
        self.assertEqual(len(r_ok["child_lots"]), 2)
        self.assertEqual(r_ok["child_lots"][0]["parent_lot_no"], "LOT-20261209-0002")
        self.assertEqual(r_ok["child_lots"][0]["status"], "PENDING_INSPECTION")
        self.assertEqual(r_ok["child_lots"][1]["status"], "RETURNED")

    def test_TC016_and_TC017_urgent_release_and_reversal_rule008(self):
        """TC-016 & TC-017 (FR-006, EX-03, RULE-008): Dual-sign urgent release + recall alert; reversal blocked if ERP posted."""
        # TC-016: Dual-sign urgent release locks finished goods shipment
        c_u, r_u = self.req("POST", "/api/v1/iqc/orders/IQC-20261209-0001/urgent-release", user_id="qm_li", body={
            "co_signer_id": "prod_dir", "reason": "冲压线急缺料双签放行"
        })
        self.assertEqual(c_u, 200)
        self.assertEqual(r_u["order"]["status"], "URGENT_RELEASED")
        self.assertTrue(r_u["order"]["fg_shipment_lock"])

        # Follow-up inspection fails -> keeps fg_shipment_lock & raises recall_alert (EX-03)
        c_fail, r_fail = self.req("POST", "/api/v1/iqc/orders/IQC-20261209-0001/submit", user_id="iqc_zhang", body={
            "items": [{"code": "DIM-01", "measured": 1.75}],
            "intended_status": "HOLD_REJECTED",
            "photos": ["IMG_RECALL.jpg"]
        })
        self.assertEqual(c_fail, 200)
        self.assertTrue(r_fail["recall_alert"])
        self.assertTrue(r_fail["order"]["fg_shipment_lock"])

        # TC-017: Unposted PASSED lot can be reversed; ERP-posted lot blocked by RULE-008
        c_rev1, r_rev1 = self.req("POST", "/api/v1/iqc/orders/IQC-20261209-0003/reverse", user_id="qm_li", body={"reason": "复核发现膜厚仪未校准"})
        self.assertEqual(c_rev1, 200)
        self.assertEqual(r_rev1["order"]["status"], "INSPECTING")
        self.assertTrue(r_rev1["order"]["is_stock_locked"])

        c_rev2, r_rev2 = self.req("POST", "/api/v1/iqc/orders/IQC-20261208-0041/reverse", user_id="qm_li", body={"reason": "尝试反审核已过账单"})
        self.assertEqual(c_rev2, 422)
        self.assertEqual(r_rev2["error"], "ERP_ALREADY_POSTED")

    def test_TC018_and_TC019_traceability_immutable_audit_and_plant_isolation(self):
        """TC-018 & TC-019 (FR-007, RULE-009): Trace by supplier lot, DB trigger blocks audit tamper, multi-plant isolation."""
        # TC-018: Search by supplier lot number
        c_tr, r_tr = self.req("GET", "/api/v1/trace/lots?q=HD-261207-09", user_id="qm_li")
        self.assertEqual(c_tr, 200)
        self.assertEqual(len(r_tr["orders"]), 1)
        self.assertEqual(r_tr["orders"][0]["lot_no"], "LOT-20261209-0002")
        self.assertGreaterEqual(len(r_tr["audit_logs"]), 1)

        # Verify SQLite DB trigger physically blocks UPDATE and DELETE on audit_logs (RULE-009)
        conn = get_conn(self.db_path)
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("UPDATE audit_logs SET reason = 'tampered' WHERE log_id = 1")
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("DELETE FROM audit_logs WHERE log_id = 1")
        finally:
            conn.close()

        # TC-019: Plant PLT-HN02 user cannot view or access PLT-HD01 data
        c_list, r_list = self.req("GET", "/api/v1/iqc/orders", user_id="qm_hn02")
        self.assertEqual(c_list, 200)
        self.assertEqual(len(r_list["orders"]), 0)
        c_iso, r_iso = self.req("GET", "/api/v1/iqc/orders/LOT-20261209-0001", user_id="qm_hn02")
        self.assertEqual(c_iso, 403)
        self.assertEqual(r_iso["error"], "PLANT_ISOLATION_FORBIDDEN")

    def test_TC020_supplier_dashboard_and_dynamic_tightening(self):
        """TC-020 (FR-008, RULE-010): 2 failures in recent 5 lots triggers tightening alert and SQE confirms."""
        # SUP-0209 + MAT-AL-380C already has 1 failed lot (LOT-20261209-0002). Create a 2nd failed lot.
        _, rec = self.req("POST", "/api/v1/iqc/receipts/scan", user_id="wh_wang", body={
            "erp_receipt_no": "REC-TIGHT-02", "material_code": "MAT-AL-380C",
            "supplier_code": "SUP-0209", "supplier_name": "宏达铝合金压铸厂", "received_qty": 200
        })
        doc_no = rec["order"]["doc_no"]
        c_sub, _ = self.req("POST", f"/api/v1/iqc/orders/{doc_no}/submit", user_id="iqc_zhang", body={
            "items": [{"code": "DIM-11", "measured": 42.10}],
            "intended_status": "HOLD_REJECTED",
            "photos": ["IMG_TIGHT.jpg"]
        })
        self.assertEqual(c_sub, 200)

        # Dashboard must report tightening alert for SUP-0209 + MAT-AL-380C
        c_d, dash = self.req("GET", "/api/v1/analytics/suppliers/dashboard", user_id="sqe_zhao")
        self.assertEqual(c_d, 200)
        alerts = [a for a in dash["tightening_alerts"] if a["material_code"] == "MAT-AL-380C"]
        self.assertEqual(len(alerts), 1)
        self.assertFalse(alerts[0]["applied"])

        # SQE applies tightening -> subsequent lot uses TIGHTENED level
        c_ap, _ = self.req("POST", "/api/v1/analytics/tightening/apply", user_id="sqe_zhao", body={"material_code": "MAT-AL-380C"})
        self.assertEqual(c_ap, 200)
        _, next_lot = self.req("POST", "/api/v1/iqc/receipts/scan", user_id="wh_wang", body={
            "erp_receipt_no": "REC-TIGHT-03", "material_code": "MAT-AL-380C",
            "supplier_code": "SUP-0209", "supplier_name": "宏达铝合金压铸厂", "received_qty": 200
        })
        self.assertEqual(next_lot["order"]["inspection_level"], "TIGHTENED")


if __name__ == "__main__":
    unittest.main()
