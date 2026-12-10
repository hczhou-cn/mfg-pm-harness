"""SQLite persistence layer, PRD Section 5 schema, and seed data for OEM COP System."""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "cop_data.db"


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")


def get_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    path = Path(db_path) if db_path else DEFAULT_DB_PATH
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    display_name TEXT NOT NULL,
    role_code TEXT NOT NULL,
    role_name TEXT NOT NULL,
    plant_code TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS system_meta (
    meta_key TEXT PRIMARY KEY,
    meta_value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cop_baseline_model (
    id TEXT PRIMARY KEY,
    announcement_model TEXT NOT NULL,
    announcement_batch TEXT NOT NULL,
    config_code TEXT NOT NULL,
    model_name TEXT NOT NULL,
    powertrain_type TEXT NOT NULL,
    env_disclosure_no TEXT NOT NULL DEFAULT '',
    battery_spec TEXT NOT NULL DEFAULT '',
    motor_spec TEXT NOT NULL DEFAULT '',
    tire_spec TEXT NOT NULL DEFAULT '',
    curb_weight TEXT NOT NULL DEFAULT '',
    version_no TEXT NOT NULL DEFAULT 'v1.0',
    status TEXT NOT NULL DEFAULT 'Published',
    confidential_level TEXT NOT NULL DEFAULT 'INTERNAL',
    referenced_vins INTEGER NOT NULL DEFAULT 0,
    prev_diff_json TEXT NOT NULL DEFAULT '[]',
    effective_at TEXT NOT NULL,
    UNIQUE(announcement_model, announcement_batch, config_code)
);

CREATE TABLE IF NOT EXISTS cop_ccc_certificate (
    ccc_cert_no TEXT PRIMARY KEY,
    part_category TEXT NOT NULL,
    supplier_code TEXT NOT NULL,
    supplier_name TEXT NOT NULL,
    expire_date TEXT NOT NULL,
    days_left INTEGER NOT NULL,
    cert_status TEXT NOT NULL DEFAULT 'Valid',
    warning_level TEXT NOT NULL DEFAULT 'NONE',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cop_controlled_part (
    id TEXT PRIMARY KEY,
    config_code TEXT NOT NULL,
    control_category TEXT NOT NULL,
    part_no TEXT NOT NULL,
    part_name TEXT NOT NULL,
    supplier_code TEXT NOT NULL,
    ccc_cert_no TEXT NOT NULL,
    breakpoint_type TEXT NOT NULL DEFAULT 'IMMEDIATE',
    breakpoint_value TEXT NOT NULL DEFAULT '',
    whitelist_status TEXT NOT NULL DEFAULT 'ACTIVE',
    is_unique_sn INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS cop_ecu_baseline (
    id TEXT PRIMARY KEY,
    config_code TEXT NOT NULL,
    ecu_code TEXT NOT NULL,
    ecu_name TEXT NOT NULL,
    hw_ver TEXT NOT NULL,
    sw_ver TEXT NOT NULL,
    calid TEXT NOT NULL,
    cvn TEXT NOT NULL,
    ota_no TEXT NOT NULL,
    is_mandatory INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS cop_ecn_review (
    review_no TEXT PRIMARY KEY,
    source_ecn_no TEXT UNIQUE NOT NULL,
    source_type TEXT NOT NULL,
    title TEXT NOT NULL,
    affected_config TEXT NOT NULL,
    old_part TEXT NOT NULL,
    new_part TEXT NOT NULL,
    new_supplier_code TEXT NOT NULL DEFAULT '',
    impacted_domains_json TEXT NOT NULL DEFAULT '[]',
    initiator_id TEXT NOT NULL,
    initiator_name TEXT NOT NULL,
    approver_id TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL,
    approval_doc_no TEXT NOT NULL DEFAULT '',
    filing_completed INTEGER NOT NULL DEFAULT 0,
    breakpoint_type TEXT NOT NULL DEFAULT '',
    breakpoint_value TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cop_vehicle_profile (
    vin TEXT PRIMARY KEY,
    plant_code TEXT NOT NULL,
    baseline_id TEXT NOT NULL,
    config_code TEXT NOT NULL,
    announcement_model TEXT NOT NULL,
    model_name TEXT NOT NULL,
    powertrain_type TEXT NOT NULL,
    location TEXT NOT NULL,
    cop_status TEXT NOT NULL,
    active_hold_count INTEGER NOT NULL DEFAULT 0,
    ecu_ok INTEGER NOT NULL DEFAULT 1,
    ecu_detail TEXT NOT NULL DEFAULT '',
    eol_status TEXT NOT NULL DEFAULT 'PENDING',
    eol_photos INTEGER NOT NULL DEFAULT 0,
    ecn_tightened INTEGER NOT NULL DEFAULT 0,
    cert_status TEXT NOT NULL DEFAULT 'Pending',
    cert_no TEXT NOT NULL DEFAULT '',
    gate_token TEXT NOT NULL DEFAULT '',
    gate_token_expires_at TEXT NOT NULL DEFAULT '',
    gate_token_valid INTEGER NOT NULL DEFAULT 0,
    non_redline_note TEXT NOT NULL DEFAULT '',
    is_cop_sample INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS cop_vehicle_part_trace (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    vin TEXT NOT NULL,
    station_code TEXT NOT NULL,
    part_no TEXT NOT NULL,
    part_name TEXT NOT NULL,
    supplier_code TEXT NOT NULL,
    part_barcode TEXT NOT NULL,
    lot_no TEXT NOT NULL,
    ccc_cert_no TEXT NOT NULL,
    install_status TEXT NOT NULL DEFAULT 'ACTIVE',
    is_offline_capture INTEGER NOT NULL DEFAULT 0,
    captured_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cop_vehicle_hold_locks (
    lock_id TEXT PRIMARY KEY,
    vin TEXT NOT NULL,
    source TEXT NOT NULL,
    reason TEXT NOT NULL,
    part_to_replace TEXT NOT NULL DEFAULT '',
    containment_no TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'OPEN',
    created_at TEXT NOT NULL,
    released_at TEXT NOT NULL DEFAULT '',
    released_by TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS cop_eol_inspection (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    vin TEXT NOT NULL,
    inspector_id TEXT NOT NULL,
    overall_result TEXT NOT NULL,
    items_json TEXT NOT NULL,
    is_offline_capture INTEGER NOT NULL DEFAULT 0,
    captured_at TEXT NOT NULL,
    synced_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cop_cert_gate_log (
    gate_log_no TEXT PRIMARY KEY,
    vin TEXT NOT NULL,
    gate_result TEXT NOT NULL,
    is_redline INTEGER NOT NULL DEFAULT 0,
    diffs_json TEXT NOT NULL DEFAULT '[]',
    gate_token TEXT NOT NULL DEFAULT '',
    cert_no TEXT NOT NULL DEFAULT '',
    operator_id TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cop_test_plan_task (
    cop_task_no TEXT PRIMARY KEY,
    plant_code TEXT NOT NULL,
    announcement_model TEXT NOT NULL,
    model_name TEXT NOT NULL,
    domain TEXT NOT NULL,
    period_key TEXT NOT NULL,
    trigger_rule TEXT NOT NULL,
    sample_vin TEXT NOT NULL,
    lab_name TEXT NOT NULL,
    due_date TEXT NOT NULL,
    metric_name TEXT NOT NULL,
    limit_val REAL NOT NULL,
    measured_val REAL,
    limit_ratio_pct REAL,
    judge TEXT NOT NULL DEFAULT 'IN_PROGRESS',
    report_pdf_url TEXT NOT NULL DEFAULT '',
    UNIQUE(announcement_model, domain, period_key)
);

CREATE TABLE IF NOT EXISTS cop_containment_8d (
    containment_no TEXT PRIMARY KEY,
    plant_code TEXT NOT NULL,
    title TEXT NOT NULL,
    source TEXT NOT NULL,
    criteria TEXT NOT NULL,
    owner_name TEXT NOT NULL,
    current_d_step TEXT NOT NULL DEFAULT 'D3',
    status TEXT NOT NULL DEFAULT 'InProgress',
    affected_vins_json TEXT NOT NULL DEFAULT '[]',
    shipped_vins_json TEXT NOT NULL DEFAULT '[]',
    wms_frozen INTEGER NOT NULL DEFAULT 1,
    d_summary_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS wms_freeze_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plant_code TEXT NOT NULL,
    supplier_code TEXT NOT NULL,
    part_no TEXT NOT NULL,
    lot_no TEXT NOT NULL,
    reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'SENT',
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
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    operator_id TEXT NOT NULL,
    role_code TEXT NOT NULL,
    user_name TEXT NOT NULL,
    plant_code TEXT NOT NULL,
    terminal TEXT NOT NULL,
    action_type TEXT NOT NULL,
    detail TEXT NOT NULL,
    before_json TEXT NOT NULL DEFAULT '{}',
    after_json TEXT NOT NULL DEFAULT '{}',
    esign_hash TEXT NOT NULL
);
"""


def init_db(db_path: Optional[Path] = None, force_reset: bool = False) -> Path:
    path = Path(db_path) if db_path else DEFAULT_DB_PATH
    if force_reset and path.exists():
        path.unlink()
    conn = get_connection(path)
    try:
        conn.executescript(SCHEMA_SQL)
        cur = conn.execute("SELECT COUNT(*) AS cnt FROM users")
        if cur.fetchone()["cnt"] == 0:
            _seed_initial_data(conn)
        conn.commit()
    finally:
        conn.close()
    return path


def _seed_initial_data(conn: sqlite3.Connection) -> None:
    ts = now_iso()

    # 8 standard RBAC users + 1 Plant P02 isolated user for testing RULE-024
    users = [
        ("u_r1", "reg_admin", "cop123", "张明远(法规部)", "R1", "法规认证工程师", "ALL"),
        ("u_r2", "bom_eng", "cop123", "李浩然(研究院)", "R2", "BOM/ECN工程师", "ALL"),
        ("u_r3", "qm_director", "cop123", "陈志强(质量总监)", "R3", "基地质量总监/经理", "P01"),
        ("u_r3_grp", "grp_director", "cop123", "周宏达(集团质量副总)", "R3", "集团质量总监", "ALL"),
        ("u_r4", "cop_eng", "cop123", "王静(COP科)", "R4", "COP质量工程师", "P01"),
        ("u_r5", "ga_operator", "cop123", "刘伟(总装一班)", "R5", "总装工位操作员", "P01"),
        ("u_r6", "eol_insp", "cop123", "赵磊(EOL检测线)", "R6", "下线核查员(EOL)", "P01"),
        ("u_r7", "cert_clerk", "cop123", "孙丽(合格证室)", "R7", "合格证专员", "P01"),
        ("u_r8", "lab_sqe", "cop123", "周涛(试验中心)", "R8", "试验/SQE专员", "P01"),
        ("u_p02", "p02_qm", "cop123", "林峰(二基地质量)", "R3", "基地质量总监/经理", "P02"),
    ]
    conn.executemany(
        "INSERT INTO users(user_id, username, password, display_name, role_code, role_name, plant_code) VALUES (?,?,?,?,?,?,?)",
        users,
    )

    conn.executemany(
        "INSERT INTO system_meta(meta_key, meta_value) VALUES (?,?)",
        [
            ("whitelist_version", "2026120904"),
            ("special_release_count", "0"),
            ("mes_offline_mode", "0"),
        ],
    )

    baselines = [
        (
            "BL-001", "CQ7000BEV08", "第388批", "CFG-EV-610MAX", "星辰 E7 纯电长续航版", "BEV",
            "— (纯电免排放公开)", "宁德时代 LFP-76.8kWh / 国标24位码", "TZ210XS088 / 180kW", "235/50 R19", "1945 kg",
            "v2.0", "Published", "INTERNAL", 1420,
            json.dumps([
                {"field": "轮胎选装规格", "oldVal": "225/55 R18", "newVal": "225/55 R18; 235/50 R19 (新增)"},
                {"field": "整备质量", "oldVal": "1920 kg", "newVal": "1945 kg"},
                {"field": "VCU 软件备案号", "oldVal": "OTA-2026-0811 (v3.1.2)", "newVal": "OTA-2026-1102 (v3.2.0)"},
            ], ensure_ascii=False),
            "2026-11-15",
        ),
        (
            "BL-002", "CQ6470PHEV03", "第386批", "CFG-PHEV-120PRO", "领航 S6 插混旗舰版", "PHEV",
            "CN ZG G6 H2 08840012", "弗迪刀片 LFP-18.9kWh", "1.5T混动专用 + TZ200XSA / 145kW", "235/55 R19", "1890 kg",
            "v1.2", "Published", "INTERNAL", 2860,
            json.dumps([
                {"field": "三元催化器封装厂", "oldVal": "华域精密(S021)", "newVal": "华域精密(S021) + 威孚高科(S045)"},
                {"field": "发动机 ECU CVN", "oldVal": "A1B2C3E0", "newVal": "A1B2C3FF"},
            ], ensure_ascii=False),
            "2026-10-08",
        ),
        (
            "BL-003", "CQ6460ICE02", "第385批", "CFG-ICE-20T", "领航 S5 国六b燃油版", "ICE",
            "CN ZG G6 H1 08840009", "— (燃油车型)", "CA4GC20TD-35 / 165kW (国六b)", "225/60 R18", "1630 kg",
            "v1.0", "Published", "INTERNAL", 4820,
            json.dumps([{"field": "初始发布版本", "oldVal": "—", "newVal": "第385批首版公告基线"}], ensure_ascii=False),
            "2026-07-01",
        ),
        (
            "BL-004", "CQ7000BEV08", "第384批", "CFG-EV-610MAX", "星辰 E7 纯电长续航版(历史归档)", "BEV",
            "—", "宁德时代 LFP-76.8kWh", "TZ210XS088 / 180kW", "225/55 R18", "1920 kg",
            "v1.0", "Archived", "INTERNAL", 980, "[]", "2026-06-10",
        ),
        (
            "BL-005", "CQ9000BEV99", "第390批(未上市)", "CFG-EV-FLAGSHIP", "旗舰代号 X9 保密试制车型", "BEV",
            "—", "麒麟 100kWh 三元锂 [机密]", "双电机 400kW [机密]", "255/45 R21", "2210 kg",
            "v0.9", "Published", "SECRET", 0, "[]", "2026-12-01",
        ),
    ]
    conn.executemany(
        """INSERT INTO cop_baseline_model(
            id, announcement_model, announcement_batch, config_code, model_name, powertrain_type,
            env_disclosure_no, battery_spec, motor_spec, tire_spec, curb_weight,
            version_no, status, confidential_level, referenced_vins, prev_diff_json, effective_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        baselines,
    )

    certs = [
        ("2024011104610011", "安全带总成(CCC_A)", "S012", "奥托立夫汽车安全系统", "2027-08-20", 254, "Valid", "NONE", ts),
        ("2023011301589204", "前挡风夹层玻璃(CCC_A)", "S018", "福耀玻璃工业集团", "2027-01-02", 24, "ExpiringSoon", "ORANGE_30D", ts),
        ("2024011101623309", "LED前照灯总成(CCC_B)", "S033", "星宇车灯股份", "2027-02-05", 58, "ExpiringSoon", "YELLOW_60D", ts),
        ("2025011106701122", "动力电池系统(NEV_3E)", "S001", "宁德时代新能源", "2028-11-30", 722, "Valid", "NONE", ts),
        ("2024011208550912", "三元催化转化器(ENV)", "S021", "华域精密排放系统", "2027-09-15", 280, "Valid", "NONE", ts),
    ]
    conn.executemany(
        """INSERT INTO cop_ccc_certificate(
            ccc_cert_no, part_category, supplier_code, supplier_name, expire_date, days_left, cert_status, warning_level, updated_at
        ) VALUES (?,?,?,?,?,?,?,?,?)""",
        certs,
    )

    whitelists = [
        ("WL-01", "CFG-EV-610MAX", "NEV_3E", "BAT-768-LFP01", "76.8kWh动力电池包", "S001", "2025011106701122", "IMMEDIATE", "", "ACTIVE", 1),
        ("WL-02", "CFG-EV-610MAX", "CCC_A", "SBT-FR-88201", "主驾预紧限力安全带", "S012", "2024011104610011", "IMMEDIATE", "", "ACTIVE", 1),
        ("WL-03", "CFG-PHEV-120PRO", "ENV", "CAT-G6B-3301A", "国六b三元催化器(一供)", "S021", "2024011208550912", "IMMEDIATE", "", "ACTIVE", 0),
        ("WL-04", "CFG-PHEV-120PRO", "CCC_A", "SBT-FR-88201", "主驾预紧限力安全带", "S012", "2024011104610011", "IMMEDIATE", "", "ACTIVE", 1),
        ("WL-05", "CFG-ICE-20T", "CCC_A", "GLS-FW-51002", "前挡风夹层玻璃", "S018", "2023011301589204", "IMMEDIATE", "", "ACTIVE", 0),
        ("WL-06", "CFG-ICE-20T", "CCC_B", "LMP-HL-90210", "右前LED大灯总成", "S033", "2024011101623309", "IMMEDIATE", "", "ACTIVE", 0),
    ]
    conn.executemany(
        """INSERT INTO cop_controlled_part(
            id, config_code, control_category, part_no, part_name, supplier_code, ccc_cert_no,
            breakpoint_type, breakpoint_value, whitelist_status, is_unique_sn
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        whitelists,
    )

    ecus = [
        ("ECU-01", "CFG-EV-610MAX", "VCU", "整车控制器", "HW-VCU-4.2", "SW-3.2.0-OTA", "CAL-EV7-VCU-320", "9F4A2B1C", "OTA-2026-1102", 1),
        ("ECU-02", "CFG-EV-610MAX", "BMS", "电池管理系统", "HW-BMS-2.5", "SW-2.8.1", "CAL-EV7-BMS-281", "7C8D1E04", "OTA-2026-1102", 1),
        ("ECU-03", "CFG-PHEV-120PRO", "ECM", "发动机控制器(国六b)", "HW-BOSCH-MG1", "SW-PHEV-6B4", "CAL-S6-ECM-6B4", "A1B2C3FF", "ENV-CN6-202609", 1),
        ("ECU-04", "CFG-PHEV-120PRO", "VCU", "混动整车控制器", "HW-VCU-3.9", "SW-PHEV-2.1", "CAL-S6-VCU-210", "88AA11CC", "OTA-2026-0918", 1),
        ("ECU-05", "CFG-ICE-20T", "ECM", "发动机控制器(国六b)", "HW-UAES-ME17", "SW-ICE-20T3", "CAL-S5-ECM-203", "D4E5F611", "ENV-CN6-202607", 1),
    ]
    conn.executemany(
        """INSERT INTO cop_ecu_baseline(
            id, config_code, ecu_code, ecu_name, hw_ver, sw_ver, calid, cvn, ota_no, is_mandatory
        ) VALUES (?,?,?,?,?,?,?,?,?,?)""",
        ecus,
    )

    ecns = [
        (
            "COP-ECN-20261205-001", "PLM-ECN-2026-8841", "PLM_ECN",
            "领航 S6 插混导入二供威孚三元催化器（降本切换）", "CFG-PHEV-120PRO",
            "CAT-G6B-3301A", "CAT-G6B-3301B", "S045",
            json.dumps(["ENV", "ANNOUNCEMENT"]), "u_r2", "李浩然(研究院)", "",
            "FilingInProgress", "", 0, "", "", "2026-12-05 10:15:00",
        ),
        (
            "COP-ECN-20261207-002", "PLM-ECN-2026-8902", "OTA_SW_CHG",
            "星辰 E7 纯电 VCU 能量回收标定软件升版 v3.2.1", "CFG-EV-610MAX",
            "VCU-SW-3.2.0", "VCU-SW-3.2.1", "S001",
            json.dumps(["NEV_OTA"]), "u_r2", "李浩然(研究院)", "u_r1",
            "BreakpointReady", "MIIT-OTA-2026-1206-088", 1, "", "", "2026-12-07 15:40:00",
        ),
        (
            "COP-ECN-20261208-003", "PLM-ECN-2026-8955", "PLM_ECN",
            "星辰 E7 后备箱毛毡护板卡扣颜色变更（非受控件）", "CFG-EV-610MAX",
            "CLP-TRK-001", "CLP-TRK-002", "S099",
            "[]", "u_r2", "李浩然(研究院)", "SYSTEM",
            "Exempted", "免评自动放行", 1, "IMMEDIATE", "立即生效", "2026-12-08 09:02:00",
        ),
    ]
    conn.executemany(
        """INSERT INTO cop_ecn_review(
            review_no, source_ecn_no, source_type, title, affected_config, old_part, new_part,
            new_supplier_code, impacted_domains_json, initiator_id, initiator_name, approver_id,
            status, approval_doc_no, filing_completed, breakpoint_type, breakpoint_value, created_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        ecns,
    )

    vehicles = [
        ("LSVCA2A10R2000101", "P01", "BL-001", "CFG-EV-610MAX", "CQ7000BEV08", "星辰 E7 纯电长续航版", "BEV",
         "厂内在库未发证", "EOLPassed", 0, 1, "VCU(9F4A2B1C)✓ / BMS(7C8D1E04)✓", "PASS", 2, 0, "Pending", "", "", "", 0, "", 0),
        ("LSVCA2A12R2000102", "P01", "BL-002", "CFG-PHEV-120PRO", "CQ6470PHEV03", "领航 S6 插混旗舰版", "PHEV",
         "厂内在库未发证", "CertBlocked", 0, 0, "ECM CVN 实测 A1B2C3D4 ≠ 备案 A1B2C3FF", "PASS", 2, 0, "Blocked", "", "", "", 0, "", 0),
        ("LSVCA2A14R2000103", "P01", "BL-003", "CFG-ICE-20T", "CQ6460ICE02", "领航 S5 国六b燃油版", "ICE",
         "厂内在库未发证", "CertBlocked", 0, 1, "ECM(D4E5F611)✓", "PASS", 2, 0, "Blocked", "", "", "", 0,
         "后窗装饰能效辅贴批次同步延迟（非法规红线）", 1),
        ("LSVCA2A16R2000104", "P01", "BL-003", "CFG-ICE-20T", "CQ6460ICE02", "领航 S5 国六b燃油版", "ICE",
         "返修隔离区", "Held", 1, 1, "ECM(D4E5F611)✓", "FAIL", 1, 0, "Blocked", "", "", "", 0, "", 0),
        ("LSVCA2A18R2000105", "P01", "BL-002", "CFG-PHEV-120PRO", "CQ6470PHEV03", "领航 S6 插混旗舰版", "PHEV",
         "已发证未发运", "CertReleased", 0, 1, "ECM(A1B2C3FF)✓ / VCU(88AA11CC)✓", "PASS", 3, 0, "Issued",
         "WDC20261209008815", "GT-9981A2C4-USED", "2026-12-10 09:00:00", 0, "", 1),
        ("LSVCA2A1XR2000106", "P01", "BL-001", "CFG-EV-610MAX", "CQ7000BEV08", "星辰 E7 纯电长续航版", "BEV",
         "总装下线待检(EOL)", "PendingEOL", 0, 1, "VCU(9F4A2B1C)✓ / BMS(7C8D1E04)✓", "PENDING", 0, 1, "Pending", "", "", "", 0, "", 0),
        ("LSVCB9B11R2000201", "P02", "BL-001", "CFG-EV-610MAX", "CQ7000BEV08", "星辰 E7 纯电长续航版", "BEV",
         "已发运离厂(华东大区)", "CertReleased", 0, 1, "VCU(9F4A2B1C)✓ / BMS(7C8D1E04)✓", "PASS", 2, 0, "Issued",
         "WDC20261206007201", "GT-8812F1E0-USED", "2026-12-07 09:00:00", 0, "", 0),
    ]
    conn.executemany(
        """INSERT INTO cop_vehicle_profile(
            vin, plant_code, baseline_id, config_code, announcement_model, model_name, powertrain_type,
            location, cop_status, active_hold_count, ecu_ok, ecu_detail, eol_status, eol_photos,
            ecn_tightened, cert_status, cert_no, gate_token, gate_token_expires_at, gate_token_valid,
            non_redline_note, is_cop_sample
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        vehicles,
    )

    parts = [
        ("LSVCA2A10R2000101", "GA-L1-ST08", "BAT-768-LFP01", "76.8kWh动力电池包", "S001", "001PE24000001A6120900101", "LOT-CATL-2612", "2025011106701122", "ACTIVE", 0, ts),
        ("LSVCA2A10R2000101", "GA-L1-ST12", "SBT-FR-88201", "主驾预紧限力安全带", "S012", "SBT-S012-20261201-00101", "LOT-20261201", "2024011104610011", "ACTIVE", 0, ts),
        ("LSVCA2A12R2000102", "GA-L1-ST06", "CAT-G6B-3301A", "国六b三元催化器", "S021", "CAT-S021-20261204-00102", "LOT-HY-261204", "2024011208550912", "ACTIVE", 0, ts),
        ("LSVCA2A12R2000102", "GA-L1-ST12", "SBT-FR-88201", "主驾预紧限力安全带", "S012", "SBT-S012-20261201-00102", "LOT-20261201", "2024011104610011", "ACTIVE", 0, ts),
        ("LSVCA2A14R2000103", "GA-L1-ST04", "GLS-FW-51002", "前挡风夹层玻璃", "S018", "GLS-S018-20261205-00103", "LOT-FY-261205", "2023011301589204", "ACTIVE", 0, ts),
        ("LSVCA2A14R2000103", "GA-L1-ST15", "LMP-HL-90210", "右前LED大灯总成", "S033", "LMP-S033-20261206-00103", "LOT-XY-261206", "2024011101623309", "ACTIVE", 0, ts),
        ("LSVCA2A16R2000104", "GA-L1-ST04", "GLS-FW-51002", "前挡风夹层玻璃", "S018", "GLS-S018-20261205-00104", "LOT-FY-261205", "2023011301589204", "ACTIVE", 0, ts),
        ("LSVCA2A16R2000104", "GA-L1-ST15", "LMP-HL-90210", "右前LED大灯总成", "S033", "LMP-S033-20261206-BAD04", "LOT-XY-261206", "2024011101623309", "ACTIVE", 0, ts),
        ("LSVCA2A18R2000105", "GA-L1-ST06", "CAT-G6B-3301A", "国六b三元催化器", "S021", "CAT-S021-20261204-00105", "LOT-HY-261204", "2024011208550912", "ACTIVE", 0, ts),
        ("LSVCA2A18R2000105", "GA-L1-ST12", "SBT-FR-88201", "主驾预紧限力安全带", "S012", "SBT-S012-20261201-00105", "LOT-20261201", "2024011104610011", "ACTIVE", 0, ts),
        ("LSVCA2A1XR2000106", "GA-L1-ST08", "BAT-768-LFP01", "76.8kWh动力电池包", "S001", "001PE24000001A6120900106", "LOT-CATL-2612", "2025011106701122", "ACTIVE", 0, ts),
        ("LSVCA2A1XR2000106", "GA-L1-ST12", "SBT-FR-88201", "主驾预紧限力安全带", "S012", "SBT-S012-20261201-00106", "LOT-20261201", "2024011104610011", "ACTIVE", 0, ts),
        ("LSVCB9B11R2000201", "GA-L2-ST08", "BAT-768-LFP01", "76.8kWh动力电池包", "S001", "001PE24000001A6120600201", "LOT-CATL-2612", "2025011106701122", "ACTIVE", 0, ts),
        ("LSVCB9B11R2000201", "GA-L2-ST12", "SBT-FR-88201", "主驾预紧限力安全带", "S012", "SBT-S012-20261201-00201", "LOT-20261201", "2024011104610011", "ACTIVE", 0, ts),
    ]
    conn.executemany(
        """INSERT INTO cop_vehicle_part_trace(
            vin, station_code, part_no, part_name, supplier_code, part_barcode, lot_no, ccc_cert_no,
            install_status, is_offline_capture, captured_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        parts,
    )

    conn.execute(
        """INSERT INTO cop_vehicle_hold_locks(
            lock_id, vin, source, reason, part_to_replace, containment_no, status, created_at
        ) VALUES (?,?,?,?,?,?,?,?)""",
        ("HOLD-20261209-01", "LSVCA2A16R2000104", "下线EOL点检", "右前大灯 3C 标识印刷模糊需换件复检",
         "LMP-HL-90210", "COP-8D-20261209-001", "OPEN", "2026-12-09 09:42:00"),
    )

    cop_tests = [
        ("COP-TEST-202612-001", "P01", "CQ6460ICE02", "领航 S5 国六b燃油版", "国六环保 WLTC 排放 + OBD",
         "2026-12", "累计产量 4,820 / 5,000 台 (达96.4%阈值触发)", "LSVCA2A14R2000103",
         "中汽研(天津)排放实验室", "2026-12-22", "NOx 实测排放 (mg/km)", 35.0, None, None, "IN_PROGRESS", ""),
        ("COP-TEST-202612-002", "P01", "CQ7000BEV08", "星辰 E7 纯电长续航版", "新能源 CLTC 续驶里程与电耗 COP",
         "2026-12", "每 6 个月定期触发（距到期 12 天）", "LSVCA2A10R2000101",
         "主机厂内部新能源试验中心", "2026-12-21", "百公里电耗实测 (kWh/100km)", 14.5, 12.1, 83.4, "PASS",
         "/reports/COP-TEST-202612-002_signed.pdf"),
        ("COP-TEST-202611-009", "P01", "CQ6470PHEV03", "领航 S6 插混旗舰版", "国六 PEMS 实际道路排放抽检",
         "2026-11", "年度必检计划", "LSVCA2A18R2000105",
         "襄阳达安汽车检测中心", "2026-11-30", "PN 颗粒物数量 (×10¹¹ #/km)", 6.0, 5.28, 88.0, "WARNING_MARGIN",
         "/reports/COP-TEST-202611-009_signed.pdf"),
    ]
    conn.executemany(
        """INSERT INTO cop_test_plan_task(
            cop_task_no, plant_code, announcement_model, model_name, domain, period_key, trigger_rule,
            sample_vin, lab_name, due_date, metric_name, limit_val, measured_val, limit_ratio_pct, judge, report_pdf_url
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        cop_tests,
    )

    conn.execute(
        """INSERT INTO cop_containment_8d(
            containment_no, plant_code, title, source, criteria, owner_name, current_d_step, status,
            affected_vins_json, shipped_vins_json, wms_frozen, d_summary_json, created_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            "COP-8D-20261209-001", "P01", "领航 S5 右前 LED 大灯 3C 标识模糊批次围堵与供应商整改",
            "下线 EOL 实车核查拦截", "料号 LMP-HL-90210 / 供应商 S033 / 批次 LOT-XY-261206",
            "王静(COP科) + 周涛(SQE)", "D4", "InProgress",
            json.dumps(["LSVCA2A16R2000104"]), "[]", 1,
            json.dumps({
                "D1": "成立跨部门小组（COP质量、总装、SQE、星宇车灯品质经理）",
                "D2": "EOL 下线抽查发现 1 台车右前大灯 3C 激光打标模糊",
                "D3": "已扣车 1 台（HOLD-20261209-01），并向 WMS 冻结同批次余料 42 只",
                "D4": "初步定位供应商激光打标机焦距偏移未首件点检",
                "D5": "", "D6": "", "D7": "", "D8": "",
            }, ensure_ascii=False),
            "2026-12-09 09:45:00",
        ),
    )

    conn.executemany(
        """INSERT INTO audit_logs(
            created_at, operator_id, role_code, user_name, plant_code, terminal, action_type, detail, before_json, after_json, esign_hash
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        [
            ("2026-12-09 09:42:18", "u_r6", "R6", "赵磊(EOL检测线)", "P01", "EOL-TAB-02", "EOL_HOLD_LOCK",
             "LSVCA2A16R2000104 下线核查不合格（大灯3C标识模糊），一键扣车 HOLD-20261209-01", "{}", "{}", "sha256:9a4e1102...7c11"),
            ("2026-12-09 08:55:04", "u_r7", "R7", "孙丽(合格证室)", "P01", "PC-CERT-01", "CERT_GATE_BLOCK",
             "LSVCA2A12R2000102 四重校核红线拦截：ECM CVN(A1B2C3D4 ≠ A1B2C3FF)", "{}", "{}", "sha256:5b2f88a1...19a8"),
            ("2026-12-08 09:02:11", "SYSTEM", "SYS", "ECN自动初筛引擎", "ALL", "API-001", "ECN_AUTO_EXEMPT",
             "PLM-ECN-2026-8955 未命中一致性受控清单，5秒内自动免评放行(RULE-005)", "{}", "{}", "sha256:3e88c012...04d2"),
        ],
    )
