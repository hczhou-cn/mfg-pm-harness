"""SQLite database initialization, immutable audit triggers, and seed data for qms-iqc-workbench."""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    role TEXT NOT NULL,
    plant_code TEXT NOT NULL,
    warehouse_code TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sip_standards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plant_code TEXT NOT NULL,
    material_code TEXT NOT NULL,
    material_name TEXT NOT NULL,
    drawing_no TEXT NOT NULL,
    version TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    inspection_level TEXT NOT NULL DEFAULT 'NORMAL',
    aql_cr REAL NOT NULL DEFAULT 0.0,
    aql_ma REAL NOT NULL DEFAULT 0.65,
    aql_mi REAL NOT NULL DEFAULT 1.5,
    items_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(plant_code, material_code, version)
);

CREATE TABLE IF NOT EXISTS iqc_inspection_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_no TEXT NOT NULL UNIQUE,
    lot_no TEXT NOT NULL UNIQUE,
    parent_lot_no TEXT,
    plant_code TEXT NOT NULL,
    warehouse_code TEXT NOT NULL,
    erp_receipt_no TEXT NOT NULL,
    erp_line_no INTEGER NOT NULL DEFAULT 1,
    po_no TEXT NOT NULL,
    supplier_code TEXT NOT NULL,
    supplier_name TEXT NOT NULL,
    supplier_lot_no TEXT NOT NULL DEFAULT '',
    material_code TEXT NOT NULL,
    material_name TEXT NOT NULL,
    received_qty REAL NOT NULL,
    unit TEXT NOT NULL DEFAULT '件',
    unit_price REAL,
    sip_version TEXT,
    sip_snapshot_json TEXT,
    inspection_level TEXT NOT NULL DEFAULT 'NORMAL',
    sample_qty INTEGER DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'PENDING_INSPECTION',
    is_stock_locked INTEGER NOT NULL DEFAULT 1,
    fg_shipment_lock INTEGER NOT NULL DEFAULT 0,
    erp_stockin_posted INTEGER NOT NULL DEFAULT 0,
    inspector_id TEXT,
    inspector_name TEXT,
    is_offline_entry INTEGER NOT NULL DEFAULT 0,
    inspected_at TEXT,
    measured_json TEXT,
    measured_summary TEXT,
    defect_photos_json TEXT,
    urgent_approvers_json TEXT,
    recall_alert INTEGER NOT NULL DEFAULT 0,
    version INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(plant_code, erp_receipt_no, erp_line_no)
);

CREATE TABLE IF NOT EXISTS mrb_reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mrb_no TEXT NOT NULL UNIQUE,
    order_doc_no TEXT NOT NULL,
    lot_no TEXT NOT NULL,
    plant_code TEXT NOT NULL,
    inspector_id TEXT NOT NULL,
    inspector_name TEXT NOT NULL,
    defect_desc TEXT NOT NULL,
    eng_signed INTEGER NOT NULL DEFAULT 0,
    eng_signer TEXT,
    eng_opinion TEXT,
    prod_signed INTEGER NOT NULL DEFAULT 0,
    prod_signer TEXT,
    prod_opinion TEXT,
    decision TEXT,
    concession_scope TEXT,
    approver_id TEXT,
    approver_name TEXT,
    approved_at TEXT,
    status TEXT NOT NULL DEFAULT 'OPEN',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS idempotency_keys (
    idem_key TEXT PRIMARY KEY,
    endpoint TEXT NOT NULL,
    response_code INTEGER NOT NULL,
    response_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_logs (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    plant_code TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    action TEXT NOT NULL,
    operator_id TEXT NOT NULL,
    operator_name TEXT NOT NULL,
    operator_role TEXT NOT NULL,
    terminal_id TEXT NOT NULL DEFAULT 'PC-WEB',
    reason TEXT NOT NULL DEFAULT '',
    before_json TEXT,
    after_json TEXT,
    created_at TEXT NOT NULL
);

-- RULE-009: Enforce append-only immutable audit_logs at database layer
CREATE TRIGGER IF NOT EXISTS trg_audit_logs_no_update
BEFORE UPDATE ON audit_logs
BEGIN
    SELECT RAISE(ABORT, 'audit_logs is append-only (RULE-009): UPDATE forbidden');
END;

CREATE TRIGGER IF NOT EXISTS trg_audit_logs_no_delete
BEFORE DELETE ON audit_logs
BEGIN
    SELECT RAISE(ABORT, 'audit_logs is append-only (RULE-009): DELETE forbidden');
END;
"""


def get_conn(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Path, seed: bool = True) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = get_conn(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
        if seed:
            existing = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            if existing == 0:
                seed_data(conn)
    finally:
        conn.close()


def seed_data(conn: sqlite3.Connection) -> None:
    ts = now_iso()

    users = [
        ("wh_wang", "王五", "warehouse", "PLT-HD01", "WH-RAW-01"),
        ("iqc_zhang", "张三", "inspector", "PLT-HD01", "WH-RAW-01"),
        ("sqe_zhao", "赵敏", "sqe", "PLT-HD01", "WH-RAW-01"),
        ("mrb_eng", "林工", "mrb_eng", "PLT-HD01", "WH-RAW-01"),
        ("mrb_prod", "周主管", "mrb_prod", "PLT-HD01", "WH-RAW-01"),
        ("qm_li", "李四", "qm", "PLT-HD01", "WH-RAW-01"),
        ("prod_dir", "陈总监", "prod_dir", "PLT-HD01", "WH-RAW-01"),
        ("it_chen", "陈工", "it", "PLT-HD01", "WH-RAW-01"),
        # Isolation test user in a different plant (TC-019)
        ("qm_hn02", "华南品质经理", "qm", "PLT-HN02", "WH-RAW-02"),
    ]
    conn.executemany(
        "INSERT INTO users (user_id, display_name, role, plant_code, warehouse_code) VALUES (?, ?, ?, ?, ?)",
        users,
    )

    sip_st = [
        {"code": "DIM-01", "name": "板材厚度 (mm)", "type": "QUANTITATIVE", "defect_class": "MA", "lsl": 1.45, "usl": 1.55, "tool": "数显千分尺"},
        {"code": "DIM-02", "name": "板宽公差 (mm)", "type": "QUANTITATIVE", "defect_class": "MA", "lsl": 1198.0, "usl": 1202.0, "tool": "钢卷尺"},
        {"code": "APP-01", "name": "表面划伤/锈蚀", "type": "ATTRIBUTE", "defect_class": "MA", "lsl": None, "usl": None, "tool": "目视"},
        {"code": "DOC-01", "name": "材质证明 (MTC)", "type": "ATTRIBUTE", "defect_class": "CR", "lsl": None, "usl": None, "tool": "随货单据"},
    ]
    sip_al = [
        {"code": "DIM-11", "name": "轴承孔内径 (mm)", "type": "QUANTITATIVE", "defect_class": "CR", "lsl": 42.00, "usl": 42.05, "tool": "内径千分尺"},
        {"code": "DIM-12", "name": "安装面平面度 (mm)", "type": "QUANTITATIVE", "defect_class": "MA", "lsl": 0.00, "usl": 0.08, "tool": "塞尺"},
        {"code": "APP-11", "name": "气孔/冷隔/裂纹", "type": "ATTRIBUTE", "defect_class": "CR", "lsl": None, "usl": None, "tool": "放大镜"},
    ]
    sip_bolt = [
        {"code": "DIM-21", "name": "螺纹通止规检查", "type": "ATTRIBUTE", "defect_class": "MA", "lsl": None, "usl": None, "tool": "环规"},
        {"code": "DIM-22", "name": "镀层膜厚 (μm)", "type": "QUANTITATIVE", "defect_class": "MA", "lsl": 8.0, "usl": 15.0, "tool": "膜厚仪"},
        {"code": "APP-21", "name": "混料/漏镀/毛刺", "type": "ATTRIBUTE", "defect_class": "CR", "lsl": None, "usl": None, "tool": "目视"},
    ]

    sips = [
        ("PLT-HD01", "MAT-ST-235B", "冷轧钢板 Q235B (1.5mm)", "DWG-HD-1028", "V1.2", "ACTIVE", "NORMAL", 0.0, 0.65, 1.5, json.dumps(sip_st, ensure_ascii=False), ts),
        ("PLT-HD01", "MAT-AL-380C", "高压压铸铝壳体毛坯 ADC12", "DWG-HD-2091", "V2.0", "ACTIVE", "NORMAL", 0.0, 0.40, 1.0, json.dumps(sip_al, ensure_ascii=False), ts),
        ("PLT-HD01", "MAT-EL-M825", "镀锌法兰螺栓 M8×25 (10.9级)", "DWG-HD-3014", "V1.0", "ACTIVE", "NORMAL", 0.0, 0.65, 1.5, json.dumps(sip_bolt, ensure_ascii=False), ts),
    ]
    conn.executemany(
        """INSERT INTO sip_standards
           (plant_code, material_code, material_name, drawing_no, version, status, inspection_level, aql_cr, aql_ma, aql_mi, items_json, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        sips,
    )

    orders = [
        (
            "IQC-20261209-0001", "LOT-20261209-0001", None, "PLT-HD01", "WH-RAW-01",
            "REC-20261209-018", 1, "PO-202612-0412", "SUP-0102", "宝华精密钢材有限公司", "BH-261205-A1",
            "MAT-ST-235B", "冷轧钢板 Q235B (1.5mm)", 500, "张", 48.50,
            "V1.2", json.dumps(sip_st, ensure_ascii=False), "NORMAL", 50,
            "PENDING_INSPECTION", 1, 0, 0, None, None, 0, None, None, None, None, None, 0, 1, ts, ts
        ),
        (
            "IQC-20261209-0002", "LOT-20261209-0002", None, "PLT-HD01", "WH-RAW-01",
            "REC-20261209-019", 1, "PO-202612-0415", "SUP-0209", "宏达铝合金压铸厂", "HD-261207-09",
            "MAT-AL-380C", "高压压铸铝壳体毛坯 ADC12", 300, "件", 126.00,
            "V2.0", json.dumps(sip_al, ensure_ascii=False), "NORMAL", 50,
            "MRB_REVIEWING", 1, 0, 0, "iqc_zhang", "张三", 0, ts,
            json.dumps([{"code": "DIM-11", "measured": 42.07, "result": "FAIL"}], ensure_ascii=False),
            "轴承孔内径 42.07mm 超上限 42.05mm，系统自动拦截冻结并触发 MRB",
            json.dumps(["IMG_AL_002.jpg"]), None, 0, 2, ts, ts
        ),
        (
            "IQC-20261209-0003", "LOT-20261209-0003", None, "PLT-HD01", "WH-RAW-01",
            "REC-20261209-012", 1, "PO-202612-0398", "SUP-0315", "精工紧固件科技", "JG-261204-88",
            "MAT-EL-M825", "镀锌法兰螺栓 M8×25 (10.9级)", 2000, "颗", 0.68,
            "V1.0", json.dumps(sip_bolt, ensure_ascii=False), "NORMAL", 125,
            "PASSED", 0, 0, 0, "iqc_zhang", "张三", 0, ts,
            json.dumps([{"code": "DIM-22", "measured": 11.4, "result": "PASS"}], ensure_ascii=False),
            "抽样 125 颗，镀层膜厚 11.4μm，符合 AQL 判定合格",
            json.dumps([]), None, 0, 2, ts, ts
        ),
        (
            "IQC-20261208-0041", "LOT-20261208-0041", None, "PLT-HD01", "WH-RAW-01",
            "REC-20261208-092", 2, "PO-202612-0370", "SUP-0102", "宝华精密钢材有限公司", "BH-261203-C4",
            "MAT-ST-235B", "冷轧钢板 Q235B (1.5mm)", 400, "张", 48.50,
            "V1.2", json.dumps(sip_st, ensure_ascii=False), "NORMAL", 50,
            "PASSED", 0, 0, 1, "iqc_zhang", "张三", 0, ts,
            json.dumps([{"code": "DIM-01", "measured": 1.50, "result": "PASS"}], ensure_ascii=False),
            "合格放行且金蝶 ERP 入库单已过账",
            json.dumps([]), None, 0, 3, ts, ts
        ),
    ]
    conn.executemany(
        """INSERT INTO iqc_inspection_orders (
            doc_no, lot_no, parent_lot_no, plant_code, warehouse_code,
            erp_receipt_no, erp_line_no, po_no, supplier_code, supplier_name, supplier_lot_no,
            material_code, material_name, received_qty, unit, unit_price,
            sip_version, sip_snapshot_json, inspection_level, sample_qty,
            status, is_stock_locked, fg_shipment_lock, erp_stockin_posted,
            inspector_id, inspector_name, is_offline_entry, inspected_at,
            measured_json, measured_summary, defect_photos_json, urgent_approvers_json,
            recall_alert, version, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        orders,
    )

    conn.execute(
        """INSERT INTO mrb_reviews (
            mrb_no, order_doc_no, lot_no, plant_code, inspector_id, inspector_name,
            defect_desc, eng_signed, eng_signer, eng_opinion, prod_signed, status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            "MRB-20261209-001", "IQC-20261209-0002", "LOT-20261209-0002", "PLT-HD01",
            "iqc_zhang", "张三",
            "轴承孔内径 42.07mm 超 USL 42.05mm，系统自动拦截冻结",
            1, "林工(工艺)", "精加工余量充足，+0.02mm 经精镗后可满足装配要求，建议挑拣或限用特采",
            0, "OPEN", ts
        ),
    )

    audits = [
        ("PLT-HD01", "IQC_ORDER", "LOT-20261209-0001", "RECEIPT_LOCKED", "wh_wang", "王五", "warehouse", "PDA-WH-01", "ERP收料同步生成待检批次", None, json.dumps({"status": "PENDING_INSPECTION", "is_stock_locked": True}), ts),
        ("PLT-HD01", "IQC_ORDER", "LOT-20261209-0002", "SUBMIT_REJECTED", "iqc_zhang", "张三", "inspector", "PAD-IQC-02", "轴承孔超差自动判定不合格触发MRB", json.dumps({"status": "INSPECTING"}), json.dumps({"status": "MRB_REVIEWING", "mrb_no": "MRB-20261209-001"}), ts),
        ("PLT-HD01", "IQC_ORDER", "LOT-20261209-0003", "SUBMIT_PASSED", "iqc_zhang", "张三", "inspector", "PAD-IQC-01", "抽检合格放行", json.dumps({"status": "INSPECTING"}), json.dumps({"status": "PASSED", "is_stock_locked": False}), ts),
        ("PLT-HD01", "IQC_ORDER", "LOT-20261208-0041", "ERP_STOCKIN_POSTED", "wh_wang", "王五", "warehouse", "PDA-WH-01", "仓管扫码校验通过并完成ERP入库过账", json.dumps({"erp_stockin_posted": False}), json.dumps({"erp_stockin_posted": True}), ts),
    ]
    conn.executemany(
        """INSERT INTO audit_logs (
            plant_code, entity_type, entity_id, action, operator_id, operator_name, operator_role,
            terminal_id, reason, before_json, after_json, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        audits,
    )
    conn.commit()
