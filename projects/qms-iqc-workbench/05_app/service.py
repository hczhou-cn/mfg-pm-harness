"""Core manufacturing QMS domain service: state machine, AQL engine, RBAC, SoD, and audit logging."""

import json
import sqlite3
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from db import now_iso

PRICE_VISIBLE_ROLES = {"qm", "it", "prod_dir"}


class ServiceError(Exception):
    def __init__(self, status_code: int, code: str, message: str, detail: Optional[dict] = None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.detail = detail or {}


def calc_aql_plan(qty: float, inspection_level: str = "NORMAL") -> Dict[str, int]:
    """GB/T 2828.1 General Inspection Level II sampling plan calculator."""
    q = max(1, int(round(qty)))
    if q <= 90:
        n, ac_ma = 13, 0
    elif q <= 150:
        n, ac_ma = 20, 0
    elif q <= 280:
        n, ac_ma = 32, 1
    elif q <= 500:
        n, ac_ma = 50, 1
    elif q <= 1200:
        n, ac_ma = 80, 2
    else:
        n, ac_ma = 125, 3

    if inspection_level == "TIGHTENED":
        n = min(q, int(round(n * 1.25)))
        ac_ma = max(0, ac_ma - 1)
    elif inspection_level == "REDUCED":
        n = max(5, int(round(n * 0.5)))
        ac_ma = ac_ma + 1

    return {
        "sample_qty": min(q, n),
        "cr_ac": 0,
        "cr_re": 1,
        "ma_ac": ac_ma,
        "ma_re": ac_ma + 1,
        "mi_ac": ac_ma + 2,
        "mi_re": ac_ma + 3,
    }


def get_user(conn: sqlite3.Connection, user_id: str) -> Dict[str, Any]:
    row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
    if not row:
        raise ServiceError(401, "UNAUTHORIZED", f"无效用户身份: {user_id}")
    return dict(row)


def require_roles(user: Dict[str, Any], allowed: set, action_label: str) -> None:
    if user["role"] not in allowed:
        raise ServiceError(
            403,
            "RBAC_FORBIDDEN",
            f"权限拦截：{user['display_name']}({user['role']}) 无权执行【{action_label}】",
        )


def log_audit(
    conn: sqlite3.Connection,
    user: Dict[str, Any],
    entity_type: str,
    entity_id: str,
    action: str,
    reason: str,
    before: Optional[dict] = None,
    after: Optional[dict] = None,
    terminal_id: str = "PC-WEB",
) -> None:
    conn.execute(
        """INSERT INTO audit_logs (
            plant_code, entity_type, entity_id, action, operator_id, operator_name, operator_role,
            terminal_id, reason, before_json, after_json, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            user["plant_code"],
            entity_type,
            entity_id,
            action,
            user["user_id"],
            user["display_name"],
            user["role"],
            terminal_id,
            reason,
            json.dumps(before, ensure_ascii=False) if before is not None else None,
            json.dumps(after, ensure_ascii=False) if after is not None else None,
            now_iso(),
        ),
    )


def serialize_order(row: sqlite3.Row, user: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(row)
    # Field-level sensitivity masking (TC-003)
    if user["role"] not in PRICE_VISIBLE_ROLES:
        d["unit_price"] = None
    d["is_stock_locked"] = bool(d["is_stock_locked"])
    d["fg_shipment_lock"] = bool(d["fg_shipment_lock"])
    d["erp_stockin_posted"] = bool(d["erp_stockin_posted"])
    d["is_offline_entry"] = bool(d["is_offline_entry"])
    d["recall_alert"] = bool(d["recall_alert"])
    for jcol, key in [
        ("sip_snapshot_json", "sip_items"),
        ("measured_json", "measured_items"),
        ("defect_photos_json", "defect_photos"),
        ("urgent_approvers_json", "urgent_approvers"),
    ]:
        raw = d.pop(jcol, None)
        d[key] = json.loads(raw) if raw else []
    d["aql_plan"] = calc_aql_plan(d["received_qty"], d["inspection_level"])
    return d


def next_seq(conn: sqlite3.Connection, table: str, col: str, prefix: str) -> str:
    today = datetime.now().strftime("%Y%m%d")
    pat = f"{prefix}-{today}-%"
    count = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE {col} LIKE ?", (pat,)).fetchone()[0]
    seq = count + 1
    while True:
        cand = f"{prefix}-{today}-{seq:04d}"
        exists = conn.execute(f"SELECT 1 FROM {table} WHERE {col} = ?", (cand,)).fetchone()
        if not exists:
            return cand
        seq += 1


def list_users(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    return [dict(r) for r in conn.execute("SELECT * FROM users ORDER BY plant_code, user_id").fetchall()]


def list_orders(conn: sqlite3.Connection, user: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM iqc_inspection_orders WHERE plant_code = ? ORDER BY id DESC",
        (user["plant_code"],),
    ).fetchall()
    return [serialize_order(r, user) for r in rows]


def get_order_by_doc_or_lot(conn: sqlite3.Connection, user: Dict[str, Any], key: str) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM iqc_inspection_orders WHERE doc_no = ? OR lot_no = ?",
        (key, key),
    ).fetchone()
    if not row:
        raise ServiceError(404, "ORDER_NOT_FOUND", f"未找到单据或批次: {key}")
    if row["plant_code"] != user["plant_code"]:
        raise ServiceError(
            403,
            "PLANT_ISOLATION_FORBIDDEN",
            f"多工厂数据隔离拦截：当前账号所属 {user['plant_code']} 无权访问 {row['plant_code']} 数据",
        )
    return row


# FR-001: Scan ERP receipt -> generate unique locked lot (RULE-001, RULE-002)
def scan_receipt(conn: sqlite3.Connection, user: Dict[str, Any], body: Dict[str, Any], terminal_id: str) -> Dict[str, Any]:
    require_roles(user, {"warehouse", "sqe", "qm", "it"}, "收料扫码建单")
    erp_receipt_no = (body.get("erp_receipt_no") or "").strip()
    erp_line_no = int(body.get("erp_line_no", 1))
    material_code = (body.get("material_code") or "").strip()
    received_qty = float(body.get("received_qty", 0))
    if not erp_receipt_no or not material_code:
        raise ServiceError(422, "INVALID_PARAMS", "erp_receipt_no 与 material_code 为必填项")
    if received_qty <= 0:
        raise ServiceError(422, "INVALID_QTY", "来料数量 received_qty 必须大于 0")

    # RULE-001: Idempotent duplicate receipt line check
    dup = conn.execute(
        "SELECT doc_no, lot_no FROM iqc_inspection_orders WHERE plant_code = ? AND erp_receipt_no = ? AND erp_line_no = ?",
        (user["plant_code"], erp_receipt_no, erp_line_no),
    ).fetchone()
    if dup:
        log_audit(
            conn, user, "ERP_RECEIPT", f"{erp_receipt_no}#{erp_line_no}", "IDEMPOTENT_BLOCK",
            "重复推送/扫码同一收料行被 RULE-001 拦截", None, dict(dup), terminal_id
        )
        conn.commit()
        raise ServiceError(
            409,
            "DUPLICATE_RECEIPT",
            f"幂等拦截(RULE-001)：收料单 {erp_receipt_no} 第 {erp_line_no} 行已生成批次 {dup['lot_no']}",
            {"existing_lot_no": dup["lot_no"], "existing_doc_no": dup["doc_no"]},
        )

    sip = conn.execute(
        "SELECT * FROM sip_standards WHERE plant_code = ? AND material_code = ? AND status = 'ACTIVE' ORDER BY id DESC LIMIT 1",
        (user["plant_code"], material_code),
    ).fetchone()
    sip_ver = sip["version"] if sip else "DEFAULT-V1.0"
    sip_items = sip["items_json"] if sip else json.dumps([
        {"code": "GEN-01", "name": "通用外观及质保书核对", "type": "ATTRIBUTE", "defect_class": "MA", "lsl": None, "usl": None, "tool": "目视"}
    ], ensure_ascii=False)
    insp_level = sip["inspection_level"] if sip else "NORMAL"
    mat_name = body.get("material_name") or (sip["material_name"] if sip else material_code)
    aql = calc_aql_plan(received_qty, insp_level)

    doc_no = next_seq(conn, "iqc_inspection_orders", "doc_no", "IQC")
    lot_no = next_seq(conn, "iqc_inspection_orders", "lot_no", "LOT")
    ts = now_iso()

    conn.execute(
        """INSERT INTO iqc_inspection_orders (
            doc_no, lot_no, parent_lot_no, plant_code, warehouse_code,
            erp_receipt_no, erp_line_no, po_no, supplier_code, supplier_name, supplier_lot_no,
            material_code, material_name, received_qty, unit, unit_price,
            sip_version, sip_snapshot_json, inspection_level, sample_qty,
            status, is_stock_locked, fg_shipment_lock, erp_stockin_posted,
            version, created_at, updated_at
        ) VALUES (?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING_INSPECTION', 1, 0, 0, 1, ?, ?)""",
        (
            doc_no, lot_no, user["plant_code"], user["warehouse_code"],
            erp_receipt_no, erp_line_no,
            body.get("po_no") or "PO-202612-NEW",
            body.get("supplier_code") or "SUP-0102",
            body.get("supplier_name") or "宝华精密钢材有限公司",
            body.get("supplier_lot_no") or f"SL-{lot_no[-4:]}",
            material_code, mat_name, received_qty,
            body.get("unit") or "件",
            float(body["unit_price"]) if body.get("unit_price") is not None else 50.0,
            sip_ver, sip_items, insp_level, aql["sample_qty"], ts, ts,
        ),
    )
    log_audit(
        conn, user, "IQC_ORDER", lot_no, "RECEIPT_LOCKED",
        f"ERP 收料同步 {erp_receipt_no}#{erp_line_no} 生成待检锁定批次",
        None, {"doc_no": doc_no, "lot_no": lot_no, "status": "PENDING_INSPECTION", "is_stock_locked": True, "sip_version": sip_ver},
        terminal_id,
    )
    conn.commit()
    row = conn.execute("SELECT * FROM iqc_inspection_orders WHERE doc_no = ?", (doc_no,)).fetchone()
    return serialize_order(row, user)


# FR-002: Warehouse stock-in check (RULE-003)
def stockin_check(conn: sqlite3.Connection, user: Dict[str, Any], lot_no: str, body: Dict[str, Any], terminal_id: str) -> Dict[str, Any]:
    require_roles(user, {"warehouse", "sqe", "qm", "it"}, "仓管入库防错校验")
    row = get_order_by_doc_or_lot(conn, user, lot_no)
    status = row["status"]
    locked = bool(row["is_stock_locked"])
    confirm_post = bool(body.get("confirm_post", False))

    if locked or status not in {"PASSED", "MRB_CONCESSION"}:
        log_audit(
            conn, user, "IQC_ORDER", row["lot_no"], "STOCKIN_BLOCKED",
            f"违规尝试将状态为 {status} 的冻结批次入良品仓，被 RULE-003 拦截",
            {"status": status, "is_stock_locked": locked},
            {"allowed": False},
            terminal_id,
        )
        conn.commit()
        raise ServiceError(
            422,
            "STOCKIN_BLOCKED",
            f"红屏强拦截(RULE-003)：批次 {row['lot_no']} 当前状态为 {status} 且处于入库锁定状态，禁止入良品仓！",
            {"lot_no": row["lot_no"], "status": status, "is_stock_locked": locked},
        )

    level = "allow" if status == "PASSED" else "warn"
    msg = "绿灯放行：允许入良品仓" if status == "PASSED" else "黄灯特采放行：须贴黄色特采标识并专区隔离入库"

    if confirm_post and not bool(row["erp_stockin_posted"]):
        conn.execute(
            "UPDATE iqc_inspection_orders SET erp_stockin_posted = 1, updated_at = ? WHERE id = ?",
            (now_iso(), row["id"]),
        )
        log_audit(
            conn, user, "IQC_ORDER", row["lot_no"], "ERP_STOCKIN_POSTED",
            f"仓管扫码校验通过并确认上架过账(库位:{body.get('bin_code', 'A-01-01')})",
            {"erp_stockin_posted": False},
            {"erp_stockin_posted": True, "status": status},
            terminal_id,
        )
        conn.commit()
        row = conn.execute("SELECT * FROM iqc_inspection_orders WHERE id = ?", (row["id"],)).fetchone()

    return {
        "allowed": True,
        "level": level,
        "message": msg,
        "order": serialize_order(row, user),
    }


# FR-003: SIP version management (RULE-004)
def list_sips(conn: sqlite3.Connection, user: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM sip_standards WHERE plant_code = ? AND status = 'ACTIVE' ORDER BY material_code",
        (user["plant_code"],),
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["items"] = json.loads(d.pop("items_json"))
        d["sample_500"] = calc_aql_plan(500, d["inspection_level"])
        out.append(d)
    return out


def publish_sip(conn: sqlite3.Connection, user: Dict[str, Any], body: Dict[str, Any], terminal_id: str) -> Dict[str, Any]:
    require_roles(user, {"sqe", "qm", "it"}, "发布新版 SIP 检验规范")
    material_code = (body.get("material_code") or "").strip()
    if not material_code:
        raise ServiceError(422, "INVALID_PARAMS", "material_code 不能为空")

    old = conn.execute(
        "SELECT * FROM sip_standards WHERE plant_code = ? AND material_code = ? AND status = 'ACTIVE' ORDER BY id DESC LIMIT 1",
        (user["plant_code"], material_code),
    ).fetchone()

    items = body.get("items")
    if items is None:
        if not old:
            raise ServiceError(422, "INVALID_PARAMS", "新建物料 SIP 必须提供检验项 items")
        items = json.loads(old["items_json"])

    # Boundary validation (TC-007)
    for it in items:
        if it.get("type") == "QUANTITATIVE":
            lsl, usl = it.get("lsl"), it.get("usl")
            if lsl is None or usl is None or float(lsl) > float(usl):
                raise ServiceError(
                    422,
                    "INVALID_SPEC_RANGE",
                    f"检验项 {it.get('code')} 规格上下限非法：LSL({lsl}) 不得大于 USL({usl})",
                )

    new_version = (body.get("version") or "").strip()
    if not new_version:
        if old:
            parts = old["version"].lstrip("V").split(".")
            new_version = f"V{parts[0]}.{int(parts[1]) + 1}" if len(parts) == 2 and parts[1].isdigit() else "V2.0"
        else:
            new_version = "V1.0"

    if old:
        conn.execute("UPDATE sip_standards SET status = 'ARCHIVED' WHERE id = ?", (old["id"],))

    ts = now_iso()
    conn.execute(
        """INSERT INTO sip_standards (
            plant_code, material_code, material_name, drawing_no, version, status,
            inspection_level, aql_cr, aql_ma, aql_mi, items_json, created_at
        ) VALUES (?, ?, ?, ?, ?, 'ACTIVE', ?, ?, ?, ?, ?, ?)""",
        (
            user["plant_code"],
            material_code,
            body.get("material_name") or (old["material_name"] if old else material_code),
            body.get("drawing_no") or (old["drawing_no"] if old else "DWG-NEW"),
            new_version,
            body.get("inspection_level") or (old["inspection_level"] if old else "NORMAL"),
            float(body.get("aql_cr", old["aql_cr"] if old else 0.0)),
            float(body.get("aql_ma", old["aql_ma"] if old else 0.65)),
            float(body.get("aql_mi", old["aql_mi"] if old else 1.5)),
            json.dumps(items, ensure_ascii=False),
            ts,
        ),
    )
    log_audit(
        conn, user, "SIP_STANDARD", material_code, "SIP_VERSION_PUBLISHED",
        f"发布新版 SIP {new_version}，历史检验单快照不受影响(RULE-004)",
        {"version": old["version"]} if old else None,
        {"version": new_version},
        terminal_id,
    )
    conn.commit()
    created = conn.execute(
        "SELECT * FROM sip_standards WHERE plant_code = ? AND material_code = ? AND version = ?",
        (user["plant_code"], material_code, new_version),
    ).fetchone()
    d = dict(created)
    d["items"] = json.loads(d.pop("items_json"))
    return d


# FR-004: Submit IQC inspection with AQL auto-judgment & idempotency (RULE-005, RULE-006, EX-05)
def submit_inspection(
    conn: sqlite3.Connection,
    user: Dict[str, Any],
    doc_no: str,
    body: Dict[str, Any],
    idem_key: Optional[str],
    terminal_id: str,
) -> Tuple[int, Dict[str, Any]]:
    require_roles(user, {"inspector", "sqe"}, "IQC 现场检验提交")

    if idem_key:
        cached = conn.execute("SELECT response_code, response_json FROM idempotency_keys WHERE idem_key = ?", (idem_key,)).fetchone()
        if cached:
            data = json.loads(cached["response_json"])
            data["idempotent_replay"] = True
            return int(cached["response_code"]), data

    row = get_order_by_doc_or_lot(conn, user, doc_no)
    if row["status"] not in {"PENDING_INSPECTION", "INSPECTING", "URGENT_RELEASED"}:
        raise ServiceError(422, "INVALID_STATE", f"当前状态 {row['status']} 不允许执行检验提交")

    sip_items = json.loads(row["sip_snapshot_json"] or "[]")
    sip_map = {it["code"]: it for it in sip_items}
    aql = calc_aql_plan(row["received_qty"], row["inspection_level"])
    submitted_items = body.get("items") or []
    photos = body.get("photos") or []
    intended = (body.get("intended_status") or "").strip().upper()
    note = (body.get("note") or "").strip()
    is_offline = bool(body.get("is_offline_entry", False))
    inspected_at = body.get("client_inspected_at") or now_iso()

    cr_fail = 0
    ma_fail = 0
    fail_reasons = []
    evaluated = []

    for sub in submitted_items:
        code = sub.get("code")
        spec = sip_map.get(code)
        if not spec:
            continue
        if spec["type"] == "QUANTITATIVE":
            val = float(sub.get("measured"))
            lsl, usl = float(spec["lsl"]), float(spec["usl"])
            out = val < lsl or val > usl
            evaluated.append({"code": code, "measured": val, "result": "FAIL" if out else "PASS"})
            if out:
                if spec["defect_class"] == "CR":
                    cr_fail += 1
                else:
                    ma_fail += 1
                fail_reasons.append(f"{spec['name']} 实测 {val} 超出 [{lsl}, {usl}]")
        else:
            defects = int(sub.get("defect_qty", 0))
            limit = 0 if spec["defect_class"] == "CR" else aql["ma_ac"]
            out = defects > limit
            evaluated.append({"code": code, "defect_qty": defects, "result": "FAIL" if out else "PASS"})
            if out:
                if spec["defect_class"] == "CR":
                    cr_fail += defects
                else:
                    ma_fail += defects
                fail_reasons.append(f"{spec['name']} 不良数 {defects} 超接收限 {limit}")

    auto_pass = (cr_fail == 0 and ma_fail == 0)

    # RULE-005: Hard block inspector from forcing PASS on out-of-spec lot
    if intended == "PASSED" and not auto_pass:
        log_audit(
            conn, user, "IQC_ORDER", row["doc_no"], "RULE_005_BLOCKED",
            "检验员尝试强改超差批次为合格被 RULE-005 拦截",
            {"status": row["status"]},
            {"fail_reasons": fail_reasons},
            terminal_id,
        )
        conn.commit()
        raise ServiceError(
            422,
            "RULE_005_AQL_REJECT",
            f"规则拦截(RULE-005)：实测超差或超 AQL 拒收限({'; '.join(fail_reasons)})，严禁检验员强行判合格，必须提交不合格走 MRB！",
            {"fail_reasons": fail_reasons},
        )

    final_is_pass = auto_pass if not intended else (intended == "PASSED")
    if not final_is_pass and len(photos) == 0:
        raise ServiceError(422, "PHOTO_REQUIRED", "判定不合格时必须上传至少 1 张不良现场照片")

    prev_status = row["status"]
    was_urgent = prev_status == "URGENT_RELEASED" or bool(row["fg_shipment_lock"])
    mrb_no = None
    recall_alert = 0

    if final_is_pass:
        new_status = "PASSED"
        new_locked = 0
        new_fg_lock = 0  # Unlock finished goods shipment if urgent release passed follow-up
        summary = f"抽检达标合格放行。{note}".strip()
    else:
        new_status = "MRB_REVIEWING"
        new_locked = 1
        new_fg_lock = 1 if was_urgent else 0
        recall_alert = 1 if was_urgent else 0  # EX-03: Recall alert on failed urgent follow-up!
        summary = f"{'；'.join(fail_reasons) or '现场判定不合格'}。{note}".strip()
        mrb_no = next_seq(conn, "mrb_reviews", "mrb_no", "MRB")
        conn.execute(
            """INSERT INTO mrb_reviews (
                mrb_no, order_doc_no, lot_no, plant_code, inspector_id, inspector_name,
                defect_desc, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'OPEN', ?)""",
            (mrb_no, row["doc_no"], row["lot_no"], row["plant_code"], user["user_id"], user["display_name"], summary, now_iso()),
        )

    conn.execute(
        """UPDATE iqc_inspection_orders
           SET status = ?, is_stock_locked = ?, fg_shipment_lock = ?, recall_alert = ?,
               inspector_id = ?, inspector_name = ?, is_offline_entry = ?, inspected_at = ?,
               measured_json = ?, measured_summary = ?, defect_photos_json = ?,
               version = version + 1, updated_at = ?
           WHERE id = ?""",
        (
            new_status, new_locked, new_fg_lock, recall_alert,
            user["user_id"], user["display_name"], 1 if is_offline else 0, inspected_at,
            json.dumps(evaluated, ensure_ascii=False), summary, json.dumps(photos, ensure_ascii=False),
            now_iso(), row["id"],
        ),
    )

    log_audit(
        conn, user, "IQC_ORDER", row["doc_no"],
        "SUBMIT_PASSED" if final_is_pass else "SUBMIT_REJECTED",
        f"{'[离线补录] ' if is_offline else ''}{summary}",
        {"status": prev_status, "is_stock_locked": bool(row["is_stock_locked"])},
        {"status": new_status, "is_stock_locked": bool(new_locked), "mrb_no": mrb_no, "recall_alert": bool(recall_alert), "is_offline_entry": is_offline},
        terminal_id,
    )

    updated = conn.execute("SELECT * FROM iqc_inspection_orders WHERE id = ?", (row["id"],)).fetchone()
    payload = {
        "order": serialize_order(updated, user),
        "mrb_no": mrb_no,
        "recall_alert": bool(recall_alert),
        "idempotent_replay": False,
    }
    if idem_key:
        conn.execute(
            "INSERT OR IGNORE INTO idempotency_keys (idem_key, endpoint, response_code, response_json, created_at) VALUES (?, ?, 200, ?, ?)",
            (idem_key, f"POST /api/v1/iqc/orders/{doc_no}/submit", json.dumps(payload, ensure_ascii=False), now_iso()),
        )
    conn.commit()
    return 200, payload


# FR-005: MRB list, countersign, final decision & EX-01 lot split
def list_mrbs(conn: sqlite3.Connection, user: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM mrb_reviews WHERE plant_code = ? ORDER BY id DESC",
        (user["plant_code"],),
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["eng_signed"] = bool(d["eng_signed"])
        d["prod_signed"] = bool(d["prod_signed"])
        out.append(d)
    return out


def sign_mrb(conn: sqlite3.Connection, user: Dict[str, Any], mrb_no: str, body: Dict[str, Any], terminal_id: str) -> Dict[str, Any]:
    require_roles(user, {"mrb_eng", "mrb_prod", "sqe", "qm"}, "MRB 部门线上会签")
    m = conn.execute("SELECT * FROM mrb_reviews WHERE mrb_no = ?", (mrb_no,)).fetchone()
    if not m:
        raise ServiceError(404, "MRB_NOT_FOUND", f"未找到 MRB 单: {mrb_no}")
    if m["plant_code"] != user["plant_code"]:
        raise ServiceError(403, "PLANT_ISOLATION_FORBIDDEN", "跨工厂数据隔离拦截")
    if m["status"] != "OPEN":
        raise ServiceError(422, "MRB_CLOSED", "该 MRB 审理单已完结")

    dept = (body.get("dept") or ("eng" if user["role"] == "mrb_eng" else "prod")).lower()
    opinion = (body.get("opinion") or "同意按评审条件处置").strip()
    if dept == "eng":
        conn.execute(
            "UPDATE mrb_reviews SET eng_signed = 1, eng_signer = ?, eng_opinion = ? WHERE id = ?",
            (f"{user['display_name']}(工艺)", opinion, m["id"]),
        )
    else:
        conn.execute(
            "UPDATE mrb_reviews SET prod_signed = 1, prod_signer = ?, prod_opinion = ? WHERE id = ?",
            (f"{user['display_name']}(生产)", opinion, m["id"]),
        )
    log_audit(conn, user, "MRB_REVIEW", mrb_no, "MRB_SIGNED", f"{dept} 会签: {opinion}", None, {"dept": dept, "signer": user["display_name"]}, terminal_id)
    conn.commit()
    updated = dict(conn.execute("SELECT * FROM mrb_reviews WHERE id = ?", (m["id"],)).fetchone())
    updated["eng_signed"] = bool(updated["eng_signed"])
    updated["prod_signed"] = bool(updated["prod_signed"])
    return updated


def decide_mrb(conn: sqlite3.Connection, user: Dict[str, Any], mrb_no: str, body: Dict[str, Any], terminal_id: str) -> Dict[str, Any]:
    m = conn.execute("SELECT * FROM mrb_reviews WHERE mrb_no = ?", (mrb_no,)).fetchone()
    if not m:
        raise ServiceError(404, "MRB_NOT_FOUND", f"未找到 MRB 单: {mrb_no}")
    if m["plant_code"] != user["plant_code"]:
        raise ServiceError(403, "PLANT_ISOLATION_FORBIDDEN", "跨工厂数据隔离拦截")

    # RULE-007: SoD check first + RBAC
    if user["user_id"] == m["inspector_id"]:
        log_audit(conn, user, "MRB_REVIEW", mrb_no, "SOD_BLOCKED", "原检验员尝试终审自己提交的不合格单被 RULE-007 阻断", None, {"user_id": user["user_id"]}, terminal_id)
        conn.commit()
        raise ServiceError(403, "SOD_VIOLATION", "职责分离拦截(RULE-007)：原检验员严禁终审同一批次的 MRB 审理单！")

    require_roles(user, {"qm"}, "MRB 终审裁定")
    if m["status"] != "OPEN":
        raise ServiceError(422, "MRB_CLOSED", "该 MRB 单已终审")

    decision = (body.get("decision") or "").upper()
    if decision not in {"MRB_CONCESSION", "SORTING_REWORK", "RETURNED", "SCRAPPED"}:
        raise ServiceError(422, "INVALID_DECISION", f"无效 MRB 裁定: {decision}")

    if decision == "MRB_CONCESSION" and (not m["eng_signed"] or not m["prod_signed"]):
        raise ServiceError(422, "MISSING_COUNTERSIGN", "规则拦截(RULE-007)：让步特采终审前必须完成工艺与生产全部会签！")

    order = conn.execute("SELECT * FROM iqc_inspection_orders WHERE doc_no = ?", (m["order_doc_no"],)).fetchone()
    ts = now_iso()
    child_lots = []

    if decision == "SORTING_REWORK":
        # EX-01: Lot split conservation validation
        recheck_qty = float(body.get("recheck_qty", 0))
        return_qty = float(body.get("return_qty", 0))
        if recheck_qty <= 0 or return_qty <= 0 or abs((recheck_qty + return_qty) - float(order["received_qty"])) > 1e-6:
            raise ServiceError(
                422,
                "SPLIT_QTY_MISMATCH",
                f"拆批数量校验失败(EX-01)：复检子批({recheck_qty}) + 退货子批({return_qty}) 必须严格等于原批数量({order['received_qty']})",
            )
        conn.execute(
            "UPDATE iqc_inspection_orders SET status = 'SORTING_REWORK', is_stock_locked = 1, updated_at = ? WHERE id = ?",
            (ts, order["id"]),
        )
        for suffix, qty, st, locked, line_offset in [
            ("A", recheck_qty, "PENDING_INSPECTION", 1, 101),
            ("B", return_qty, "RETURNED", 1, 102),
        ]:
            c_doc = f"{order['doc_no']}-{suffix}"
            c_lot = f"{order['lot_no']}-{suffix}"
            conn.execute(
                """INSERT INTO iqc_inspection_orders (
                    doc_no, lot_no, parent_lot_no, plant_code, warehouse_code,
                    erp_receipt_no, erp_line_no, po_no, supplier_code, supplier_name, supplier_lot_no,
                    material_code, material_name, received_qty, unit, unit_price,
                    sip_version, sip_snapshot_json, inspection_level, sample_qty,
                    status, is_stock_locked, fg_shipment_lock, erp_stockin_posted,
                    version, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, 1, ?, ?)""",
                (
                    c_doc, c_lot, order["lot_no"], order["plant_code"], order["warehouse_code"],
                    f"{order['erp_receipt_no']}-SPLIT", order["erp_line_no"] + line_offset,
                    order["po_no"], order["supplier_code"], order["supplier_name"], order["supplier_lot_no"],
                    order["material_code"], order["material_name"], qty, order["unit"], order["unit_price"],
                    order["sip_version"], order["sip_snapshot_json"], order["inspection_level"],
                    calc_aql_plan(qty, order["inspection_level"])["sample_qty"],
                    st, locked, ts, ts,
                ),
            )
            child_lots.append({"doc_no": c_doc, "lot_no": c_lot, "parent_lot_no": order["lot_no"], "qty": qty, "status": st})
    else:
        locked = 0 if decision == "MRB_CONCESSION" else 1
        conn.execute(
            "UPDATE iqc_inspection_orders SET status = ?, is_stock_locked = ?, version = version + 1, updated_at = ? WHERE id = ?",
            (decision, locked, ts, order["id"]),
        )

    conn.execute(
        """UPDATE mrb_reviews
           SET decision = ?, concession_scope = ?, approver_id = ?, approver_name = ?, approved_at = ?, status = 'APPROVED'
           WHERE id = ?""",
        (decision, body.get("concession_scope") or "", user["user_id"], user["display_name"], ts, m["id"]),
    )
    log_audit(
        conn, user, "MRB_REVIEW", mrb_no, f"MRB_{decision}",
        body.get("comment") or f"品质经理终审裁定 {decision}",
        {"status": order["status"]},
        {"lot_status": decision, "child_lots": child_lots},
        terminal_id,
    )
    conn.commit()
    updated_order = conn.execute("SELECT * FROM iqc_inspection_orders WHERE id = ?", (order["id"],)).fetchone()
    return {"mrb_no": mrb_no, "decision": decision, "order": serialize_order(updated_order, user), "child_lots": child_lots}


# FR-006: Controlled Urgent Release (dual-signature) & Reversal (RULE-008)
def urgent_release(conn: sqlite3.Connection, user: Dict[str, Any], doc_no: str, body: Dict[str, Any], terminal_id: str) -> Dict[str, Any]:
    require_roles(user, {"qm", "prod_dir"}, "受控紧急放行审批")
    row = get_order_by_doc_or_lot(conn, user, doc_no)
    if row["status"] != "PENDING_INSPECTION":
        raise ServiceError(422, "INVALID_STATE", f"仅 PENDING_INSPECTION 状态允许申请紧急放行（当前：{row['status']}）")

    co_signer_id = (body.get("co_signer_id") or "").strip()
    reason = (body.get("reason") or "").strip()
    if not co_signer_id or co_signer_id == user["user_id"]:
        raise ServiceError(422, "DUAL_SIGN_REQUIRED", "紧急放行必须由品质经理与生产总监两名不同账号双签确认！")
    co_signer = get_user(conn, co_signer_id)
    roles_pair = {user["role"], co_signer["role"]}
    if roles_pair != {"qm", "prod_dir"}:
        raise ServiceError(403, "DUAL_SIGN_ROLES_INVALID", "双签角色必须为【品质经理(qm) + 生产总监(prod_dir)】")
    if not reason:
        raise ServiceError(422, "REASON_REQUIRED", "必须填写紧急放行理由")

    approvers = [f"{user['display_name']}({user['role']})", f"{co_signer['display_name']}({co_signer['role']})"]
    conn.execute(
        """UPDATE iqc_inspection_orders
           SET status = 'URGENT_RELEASED', is_stock_locked = 0, fg_shipment_lock = 1,
               urgent_approvers_json = ?, version = version + 1, updated_at = ?
           WHERE id = ?""",
        (json.dumps(approvers, ensure_ascii=False), now_iso(), row["id"]),
    )
    log_audit(
        conn, user, "IQC_ORDER", row["doc_no"], "URGENT_RELEASED",
        f"双签受控紧急放行({', '.join(approvers)})：{reason}",
        {"status": "PENDING_INSPECTION", "fg_shipment_lock": False},
        {"status": "URGENT_RELEASED", "fg_shipment_lock": True},
        terminal_id,
    )
    conn.commit()
    updated = conn.execute("SELECT * FROM iqc_inspection_orders WHERE id = ?", (row["id"],)).fetchone()
    return serialize_order(updated, user)


def reverse_order(conn: sqlite3.Connection, user: Dict[str, Any], doc_no: str, body: Dict[str, Any], terminal_id: str) -> Dict[str, Any]:
    require_roles(user, {"qm", "it"}, "检验单反审核/红冲")
    row = get_order_by_doc_or_lot(conn, user, doc_no)
    reason = (body.get("reason") or "").strip()
    if not reason:
        raise ServiceError(422, "REASON_REQUIRED", "反审核红冲必须填写明确原因")
    if row["status"] not in {"PASSED", "MRB_CONCESSION"}:
        raise ServiceError(422, "INVALID_STATE", f"当前状态 {row['status']} 不支持反审核")

    # RULE-008: Hard block if downstream ERP stock-in already posted
    if bool(row["erp_stockin_posted"]):
        log_audit(
            conn, user, "IQC_ORDER", row["doc_no"], "REVERSE_BLOCKED_POSTED",
            f"尝试反审核已入库过账批次被 RULE-008 阻断（原因：{reason}）",
            {"status": row["status"], "erp_stockin_posted": True},
            {"blocked": True},
            terminal_id,
        )
        conn.commit()
        raise ServiceError(
            422,
            "ERP_ALREADY_POSTED",
            "反审核阻断(RULE-008)：下游金蝶 ERP 入库单已过账，禁止直接红冲！请走仓库退库与 8D 异常流程。",
        )

    target_status = "INSPECTING" if row["status"] == "PASSED" else "HOLD_REJECTED"
    conn.execute(
        "UPDATE iqc_inspection_orders SET status = ?, is_stock_locked = 1, version = version + 1, updated_at = ? WHERE id = ?",
        (target_status, now_iso(), row["id"]),
    )
    log_audit(
        conn, user, "IQC_ORDER", row["doc_no"], "ORDER_REVERSED",
        reason,
        {"status": row["status"], "is_stock_locked": False},
        {"status": target_status, "is_stock_locked": True},
        terminal_id,
    )
    conn.commit()
    updated = conn.execute("SELECT * FROM iqc_inspection_orders WHERE id = ?", (row["id"],)).fetchone()
    return serialize_order(updated, user)


# FR-007: Traceability & immutable audit logs (RULE-009)
def trace_lots(conn: sqlite3.Connection, user: Dict[str, Any], query: str) -> Dict[str, Any]:
    q = (query or "").strip()
    if not q:
        rows = conn.execute(
            "SELECT * FROM iqc_inspection_orders WHERE plant_code = ? ORDER BY id DESC LIMIT 10",
            (user["plant_code"],),
        ).fetchall()
    else:
        like = f"%{q}%"
        rows = conn.execute(
            """SELECT * FROM iqc_inspection_orders
               WHERE plant_code = ?
                 AND (lot_no LIKE ? OR supplier_lot_no LIKE ? OR po_no LIKE ? OR doc_no LIKE ? OR parent_lot_no LIKE ?)
               ORDER BY id DESC""",
            (user["plant_code"], like, like, like, like, like),
        ).fetchall()

    orders = [serialize_order(r, user) for r in rows]
    entity_ids = set()
    for o in orders:
        entity_ids.add(o["lot_no"])
        entity_ids.add(o["doc_no"])
        if o["parent_lot_no"]:
            entity_ids.add(o["parent_lot_no"])

    if entity_ids:
        placeholders = ",".join("?" for _ in entity_ids)
        audits = [
            dict(r)
            for r in conn.execute(
                f"SELECT * FROM audit_logs WHERE plant_code = ? AND entity_id IN ({placeholders}) ORDER BY log_id DESC",
                (user["plant_code"], *entity_ids),
            ).fetchall()
        ]
    else:
        audits = []

    return {"query": q, "orders": orders, "audit_logs": audits}


def list_audit_logs(conn: sqlite3.Connection, user: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM audit_logs WHERE plant_code = ? ORDER BY log_id DESC LIMIT 100",
        (user["plant_code"],),
    ).fetchall()
    return [dict(r) for r in rows]


# FR-008: Supplier quality dashboard & dynamic tightening alert (RULE-010)
def supplier_dashboard(conn: sqlite3.Connection, user: Dict[str, Any]) -> Dict[str, Any]:
    rows = conn.execute(
        "SELECT * FROM iqc_inspection_orders WHERE plant_code = ? ORDER BY id DESC",
        (user["plant_code"],),
    ).fetchall()
    total = len(rows)
    inspected = [r for r in rows if r["status"] not in {"PENDING_INSPECTION", "INSPECTING", "URGENT_RELEASED"}]
    passed = [r for r in inspected if r["status"] == "PASSED"]
    concession = [r for r in inspected if r["status"] == "MRB_CONCESSION"]
    lrr = round((len(passed) / len(inspected) * 100), 1) if inspected else 100.0

    # Group by (supplier_code, material_code) to check RULE-010: >=2 failed in last 5 lots
    combo_map: Dict[Tuple[str, str], List[sqlite3.Row]] = {}
    sup_stats: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        combo_map.setdefault((r["supplier_code"], r["material_code"]), []).append(r)
        st = sup_stats.setdefault(r["supplier_code"], {"supplier_code": r["supplier_code"], "supplier_name": r["supplier_name"], "total": 0, "passed": 0})
        if r["status"] not in {"PENDING_INSPECTION", "INSPECTING", "URGENT_RELEASED"}:
            st["total"] += 1
            if r["status"] == "PASSED":
                st["passed"] += 1

    tightening_alerts = []
    fail_states = {"HOLD_REJECTED", "MRB_REVIEWING", "MRB_CONCESSION", "SORTING_REWORK", "RETURNED", "SCRAPPED"}
    for (sup_code, mat_code), lots in combo_map.items():
        recent5 = lots[:5]
        fail_cnt = sum(1 for x in recent5 if x["status"] in fail_states)
        if fail_cnt >= 2:
            sip = conn.execute(
                "SELECT inspection_level FROM sip_standards WHERE plant_code = ? AND material_code = ? AND status = 'ACTIVE' ORDER BY id DESC LIMIT 1",
                (user["plant_code"], mat_code),
            ).fetchone()
            cur_lvl = sip["inspection_level"] if sip else "NORMAL"
            tightening_alerts.append({
                "supplier_code": sup_code,
                "supplier_name": recent5[0]["supplier_name"],
                "material_code": mat_code,
                "material_name": recent5[0]["material_name"],
                "recent_fail_count": fail_cnt,
                "current_level": cur_lvl,
                "applied": cur_lvl == "TIGHTENED",
                "reason": f"近 {len(recent5)} 批来料中出现 {fail_cnt} 批初检不合格(RULE-010)，建议切换加严检验",
            })

    supplier_rank = []
    for s in sup_stats.values():
        rate = round(s["passed"] / s["total"] * 100, 1) if s["total"] else 100.0
        supplier_rank.append({**s, "pass_rate": rate})
    supplier_rank.sort(key=lambda x: x["pass_rate"], reverse=True)

    stockin_blocks = conn.execute(
        "SELECT COUNT(*) FROM audit_logs WHERE plant_code = ? AND action = 'STOCKIN_BLOCKED'",
        (user["plant_code"],),
    ).fetchone()[0]

    return {
        "kpis": {
            "total_lots": total,
            "pending_lots": sum(1 for r in rows if r["status"] in {"PENDING_INSPECTION", "URGENT_RELEASED"}),
            "lrr_pct": lrr,
            "concession_count": len(concession),
            "stockin_blocks": stockin_blocks,
        },
        "supplier_rank": supplier_rank,
        "tightening_alerts": tightening_alerts,
    }


def apply_tightening(conn: sqlite3.Connection, user: Dict[str, Any], body: Dict[str, Any], terminal_id: str) -> Dict[str, Any]:
    require_roles(user, {"sqe", "qm", "it"}, "确认切换加严抽检")
    material_code = (body.get("material_code") or "").strip()
    sip = conn.execute(
        "SELECT * FROM sip_standards WHERE plant_code = ? AND material_code = ? AND status = 'ACTIVE' ORDER BY id DESC LIMIT 1",
        (user["plant_code"], material_code),
    ).fetchone()
    if not sip:
        raise ServiceError(404, "SIP_NOT_FOUND", f"未找到物料 {material_code} 的生效 SIP")
    conn.execute("UPDATE sip_standards SET inspection_level = 'TIGHTENED' WHERE id = ?", (sip["id"],))
    log_audit(
        conn, user, "SIP_STANDARD", material_code, "AQL_TIGHTENED_APPLIED",
        "SQE 确认触发 RULE-010 加严抽检",
        {"inspection_level": sip["inspection_level"]},
        {"inspection_level": "TIGHTENED"},
        terminal_id,
    )
    conn.commit()
    return {"material_code": material_code, "inspection_level": "TIGHTENED"}
