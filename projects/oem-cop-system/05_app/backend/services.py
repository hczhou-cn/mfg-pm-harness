"""Core COP domain services: State machines, RULE-001~024, EX-01~10, idempotency, and audit logging."""

import json
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from .auth import ApiError, assert_plant_access, make_esign_hash, make_sha256, require_perm
from .db import now_iso


# ==================== Meta & Audit Helpers ====================
def get_meta(conn: sqlite3.Connection, key: str, default: str = "") -> str:
    row = conn.execute("SELECT meta_value FROM system_meta WHERE meta_key = ?", (key,)).fetchone()
    return row["meta_value"] if row else default


def set_meta(conn: sqlite3.Connection, key: str, val: str) -> None:
    conn.execute(
        "INSERT INTO system_meta(meta_key, meta_value) VALUES (?,?) "
        "ON CONFLICT(meta_key) DO UPDATE SET meta_value = excluded.meta_value",
        (key, str(val)),
    )


def bump_whitelist_version(conn: sqlite3.Connection) -> int:
    ver = int(get_meta(conn, "whitelist_version", "2026120904")) + 1
    set_meta(conn, "whitelist_version", str(ver))
    return ver


def write_audit(
    conn: sqlite3.Connection,
    user: dict,
    action_type: str,
    detail: str,
    terminal: str = "PC-COP-WEB",
    before_obj: Optional[dict] = None,
    after_obj: Optional[dict] = None,
    plant_override: Optional[str] = None,
) -> str:
    b_json = json.dumps(before_obj or {}, ensure_ascii=False)
    a_json = json.dumps(after_obj or {}, ensure_ascii=False)
    esign = make_esign_hash(user["user_id"], action_type, detail + a_json)
    conn.execute(
        """INSERT INTO audit_logs(
            created_at, operator_id, role_code, user_name, plant_code, terminal,
            action_type, detail, before_json, after_json, esign_hash
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (
            now_iso(),
            user["user_id"],
            user["role_code"],
            user["display_name"],
            plant_override or user["plant_code"],
            terminal,
            action_type,
            detail,
            b_json,
            a_json,
            esign,
        ),
    )
    return esign


def check_idempotency(conn: sqlite3.Connection, idem_key: str) -> Optional[Tuple[int, dict]]:
    row = conn.execute(
        "SELECT response_code, response_json FROM idempotency_keys WHERE idem_key = ?",
        (idem_key,),
    ).fetchone()
    if row:
        return int(row["response_code"]), json.loads(row["response_json"])
    return None


def save_idempotency(conn: sqlite3.Connection, idem_key: str, endpoint: str, code: int, payload: dict) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO idempotency_keys(idem_key, endpoint, response_code, response_json, created_at) VALUES (?,?,?,?,?)",
        (idem_key, endpoint, code, json.dumps(payload, ensure_ascii=False), now_iso()),
    )


# ==================== FR-001: Baselines ====================
def list_baselines(conn: sqlite3.Connection, user: dict) -> List[dict]:
    rows = conn.execute("SELECT * FROM cop_baseline_model ORDER BY id DESC").fetchall()
    can_see_secret = user["role_code"] in ("R1", "R2")
    result = []
    for r in rows:
        item = dict(r)
        if item["confidential_level"] == "SECRET" and not can_see_secret:
            continue
        item["prev_diff"] = json.loads(item.pop("prev_diff_json", "[]"))
        result.append(item)
    return result


def create_baseline(conn: sqlite3.Connection, user: dict, body: dict) -> dict:
    require_perm(user, "baseline:write", "仅 R1 法规认证工程师可创建/发布车型公告基线")
    model = (body.get("announcement_model") or "").strip()
    batch = (body.get("announcement_batch") or "").strip()
    config_code = (body.get("config_code") or "").strip()
    model_name = (body.get("model_name") or "").strip()
    powertrain = (body.get("powertrain_type") or "").strip().upper()
    env_no = (body.get("env_disclosure_no") or "").strip()
    battery_spec = (body.get("battery_spec") or "").strip()
    motor_spec = (body.get("motor_spec") or "").strip() or ("2.0T 国六b" if powertrain == "ICE" else "电驱系统 180kW")
    tire_spec = (body.get("tire_spec") or "").strip() or "235/50 R19"
    curb_weight = (body.get("curb_weight") or "").strip() or "1950 kg"
    confidential = (body.get("confidential_level") or "INTERNAL").strip().upper()

    if not all([model, batch, config_code, model_name]) or powertrain not in ("ICE", "BEV", "PHEV", "REEV"):
        raise ApiError(422, "VALIDATION_ERROR", "公告型号、批次、配置代码、名称及合法动力类型(ICE/BEV/PHEV/REEV)为必填项")

    # RULE-002: Powertrain conditional mandatory fields
    if powertrain in ("ICE", "PHEV", "REEV") and not env_no:
        raise ApiError(422, "RULE_002_ENV_REQUIRED", f"RULE-002 拦截：动力类型为 {powertrain} 时必须填写环保信息公开编号")
    if powertrain in ("BEV", "PHEV", "REEV") and not battery_spec:
        raise ApiError(422, "RULE_002_NEV_REQUIRED", f"RULE-002 拦截：动力类型为 {powertrain} 时必须填写动力电池系统规格")

    # RULE-001: Uniqueness check
    dup = conn.execute(
        "SELECT id FROM cop_baseline_model WHERE announcement_model=? AND announcement_batch=? AND config_code=?",
        (model, batch, config_code),
    ).fetchone()
    if dup:
        raise ApiError(409, "RULE_001_DUPLICATE", f"RULE-001 冲突：公告型号+批次+配置代码组合已存在 ({dup['id']})")

    cnt = conn.execute("SELECT COUNT(*) AS c FROM cop_baseline_model").fetchone()["c"]
    new_id = f"BL-{cnt + 1:03d}"
    diff = [{"field": "新建发布", "oldVal": "—", "newVal": f"{model} ({batch})"}]
    conn.execute(
        """INSERT INTO cop_baseline_model(
            id, announcement_model, announcement_batch, config_code, model_name, powertrain_type,
            env_disclosure_no, battery_spec, motor_spec, tire_spec, curb_weight,
            version_no, status, confidential_level, referenced_vins, prev_diff_json, effective_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            new_id, model, batch, config_code, model_name, powertrain,
            env_no or "— (纯电免排放公开)", battery_spec or "— (燃油车型)", motor_spec, tire_spec, curb_weight,
            "v1.0", "Published", confidential, 0, json.dumps(diff, ensure_ascii=False), now_iso()[:10],
        ),
    )
    wl_ver = bump_whitelist_version(conn)
    write_audit(conn, user, "BASELINE_PUBLISH", f"发布新公告基线 {new_id} ({model}/{powertrain})，白名单升版至 v{wl_ver}", after_obj={"id": new_id})
    conn.commit()
    return {"baseline_id": new_id, "whitelist_version": wl_ver, "status": "Published"}


def modify_or_reverse_baseline(conn: sqlite3.Connection, user: dict, baseline_id: str) -> dict:
    require_perm(user, "baseline:write", "仅 R1 法规认证工程师可操作公告基线")
    row = conn.execute("SELECT * FROM cop_baseline_model WHERE id = ?", (baseline_id,)).fetchone()
    if not row:
        raise ApiError(404, "NOT_FOUND", f"未找到基线 {baseline_id}")
    # EX-08 / RULE-001: Downstream reference check
    if row["referenced_vins"] > 0:
        write_audit(conn, user, "BASELINE_REVERSE_BLOCKED", f"EX-08 拦截：基线 {baseline_id} 已被 {row['referenced_vins']} 台 VIN 引用，禁止反审核删改")
        conn.commit()
        raise ApiError(
            422,
            "EX_08_REFERENCED_BASELINE",
            f"EX-08 拦截：基线 {baseline_id} ({row['announcement_model']} {row['version_no']}) 已被 {row['referenced_vins']} 台生产车辆引用，严禁直接修改或反审核，请派生新版本号！",
        )
    return {"baseline_id": baseline_id, "modifiable": True}


# ==================== FR-002: 3C Certificates, Whitelist, ECU ====================
def list_ccc_and_whitelist(conn: sqlite3.Connection) -> dict:
    certs = [dict(r) for r in conn.execute("SELECT * FROM cop_ccc_certificate ORDER BY days_left ASC").fetchall()]
    whitelists = [dict(r) for r in conn.execute("SELECT * FROM cop_controlled_part ORDER BY id ASC").fetchall()]
    ecus = [dict(r) for r in conn.execute("SELECT * FROM cop_ecu_baseline ORDER BY id ASC").fetchall()]
    return {
        "whitelist_version": int(get_meta(conn, "whitelist_version", "2026120904")),
        "certificates": certs,
        "whitelists": whitelists,
        "ecu_baselines": ecus,
    }


def update_ccc_cert_status(conn: sqlite3.Connection, user: dict, cert_no: str, body: dict) -> dict:
    require_perm(user, "ccc:write", "仅 R1 法规工程师或 R8 SQE 专员可更新 3C 证书状态")
    new_status = (body.get("cert_status") or "").strip()
    reason = (body.get("reason") or "监管/认证机构状态变更").strip()
    if new_status not in ("Valid", "ExpiringSoon", "Suspended", "Revoked", "Expired"):
        raise ApiError(422, "INVALID_CERT_STATUS", f"非法 3C 证书状态: {new_status}")

    cert = conn.execute("SELECT * FROM cop_ccc_certificate WHERE ccc_cert_no = ?", (cert_no,)).fetchone()
    if not cert:
        raise ApiError(404, "NOT_FOUND", f"未找到 3C 证书 {cert_no}")

    old_status = cert["cert_status"]
    warn_level = "RED_INVALID" if new_status in ("Suspended", "Revoked", "Expired") else cert["warning_level"]
    conn.execute(
        "UPDATE cop_ccc_certificate SET cert_status = ?, warning_level = ?, updated_at = ? WHERE ccc_cert_no = ?",
        (new_status, warn_level, now_iso(), cert_no),
    )

    # RULE-003 / EX-04: Auto-invalidate linked whitelist & queue WMS freeze + revoke pending cert tokens
    is_invalid = new_status in ("Suspended", "Revoked", "Expired")
    wl_status = "INVALID_CERT" if is_invalid else "ACTIVE"
    cur = conn.execute(
        "UPDATE cop_controlled_part SET whitelist_status = ? WHERE ccc_cert_no = ?",
        (wl_status, cert_no),
    )
    impacted_wl = cur.rowcount
    wl_ver = bump_whitelist_version(conn)

    wms_alerts = 0
    if is_invalid:
        parts = conn.execute("SELECT DISTINCT part_no FROM cop_controlled_part WHERE ccc_cert_no = ?", (cert_no,)).fetchall()
        for p in parts:
            conn.execute(
                "INSERT INTO wms_freeze_queue(plant_code, supplier_code, part_no, lot_no, reason, status, created_at) VALUES (?,?,?,?,?,?,?)",
                ("ALL", cert["supplier_code"], p["part_no"], "ALL_ACTIVE_LOTS", f"3C证书 {cert_no} 状态变更为 {new_status}: {reason}", "SENT", now_iso()),
            )
            wms_alerts += 1
        # RULE-016: Immediately revoke unconsumed gate_tokens of any vehicle containing parts under this cert
        conn.execute(
            """UPDATE cop_vehicle_profile SET gate_token_valid = 0
               WHERE vin IN (SELECT DISTINCT vin FROM cop_vehicle_part_trace WHERE ccc_cert_no = ? AND install_status = 'ACTIVE')""",
            (cert_no,),
        )

    write_audit(
        conn, user, "CCC_CERT_STATUS_CHANGE",
        f"3C证书 {cert_no} ({cert['supplier_name']}) {old_status} -> {new_status}，联动 {impacted_wl} 条白名单置 {wl_status}，WMS冻库 {wms_alerts} 条，MES白名单 v{wl_ver}",
        before_obj={"cert_status": old_status},
        after_obj={"cert_status": new_status, "impacted_whitelists": impacted_wl, "whitelist_version": wl_ver},
    )
    conn.commit()
    return {
        "ccc_cert_no": cert_no,
        "cert_status": new_status,
        "impacted_whitelists": impacted_wl,
        "wms_freeze_dispatched": wms_alerts,
        "whitelist_version": wl_ver,
    }


def scan_ccc_expiry(conn: sqlite3.Connection, user: dict) -> dict:
    certs = conn.execute("SELECT * FROM cop_ccc_certificate").fetchall()
    summary = {"RED_EXPIRED": 0, "ORANGE_30D": 0, "YELLOW_60D": 0, "BLUE_90D": 0, "OK": 0}
    for c in certs:
        d = int(c["days_left"])
        if d < 0:
            lvl, st = "RED_EXPIRED", "Expired"
            conn.execute("UPDATE cop_controlled_part SET whitelist_status = 'INVALID_CERT' WHERE ccc_cert_no = ?", (c["ccc_cert_no"],))
        elif d <= 30:
            lvl, st = "ORANGE_30D", "ExpiringSoon" if c["cert_status"] == "Valid" else c["cert_status"]
        elif d <= 60:
            lvl, st = "YELLOW_60D", "ExpiringSoon" if c["cert_status"] == "Valid" else c["cert_status"]
        elif d <= 90:
            lvl, st = "BLUE_90D", "ExpiringSoon" if c["cert_status"] == "Valid" else c["cert_status"]
        else:
            lvl, st = "OK", c["cert_status"]
        summary[lvl] += 1
        conn.execute("UPDATE cop_ccc_certificate SET warning_level=?, cert_status=? WHERE ccc_cert_no=?", (lvl, st, c["ccc_cert_no"]))
    write_audit(conn, user, "CCC_EXPIRY_SCAN", f"执行 3C 证书 90/60/30 天临期分级巡检: {json.dumps(summary)}")
    conn.commit()
    return summary


# ==================== FR-003 & FR-004: ECN Reviews ====================
def list_ecn_reviews(conn: sqlite3.Connection) -> List[dict]:
    rows = conn.execute("SELECT * FROM cop_ecn_review ORDER BY created_at DESC, review_no DESC").fetchall()
    res = []
    for r in rows:
        item = dict(r)
        item["impacted_domains"] = json.loads(item.pop("impacted_domains_json", "[]"))
        res.append(item)
    return res


def inbound_ecn(conn: sqlite3.Connection, user: dict, body: dict) -> Tuple[int, dict]:
    src_no = (body.get("source_ecn_no") or "").strip()
    title = (body.get("title") or "").strip()
    affected_config = (body.get("affected_config") or "CFG-EV-610MAX").strip()
    old_part = (body.get("old_part") or "").strip()
    new_part = (body.get("new_part") or "").strip()
    new_sup = (body.get("new_supplier_code") or "").strip()
    src_type = (body.get("source_type") or "PLM_ECN").strip()
    initiator_id = (body.get("initiator_id") or user["user_id"]).strip()
    initiator_name = (body.get("initiator_name") or user["display_name"]).strip()

    if not src_no or not title or not old_part or not new_part:
        raise ApiError(422, "VALIDATION_ERROR", "source_ecn_no, title, old_part, new_part 为必填项")

    existing = conn.execute("SELECT * FROM cop_ecn_review WHERE source_ecn_no = ?", (src_no,)).fetchone()
    if existing:
        return 200, {"review_no": existing["review_no"], "status": existing["status"], "idempotent": True}

    # RULE-005: Auto screen against controlled parts & ECU baselines
    hits = conn.execute(
        "SELECT DISTINCT control_category FROM cop_controlled_part WHERE part_no IN (?, ?)",
        (old_part, new_part),
    ).fetchall()
    domains = [h["control_category"] for h in hits]
    if src_type == "OTA_SW_CHG" or "ECU" in old_part.upper() or "VCU" in old_part.upper():
        if "NEV_OTA" not in domains:
            domains.append("NEV_OTA")

    cnt = conn.execute("SELECT COUNT(*) AS c FROM cop_ecn_review").fetchone()["c"]
    review_no = f"COP-ECN-20261209-{cnt + 1:03d}"

    if not domains:
        status = "Exempted"
        approval_doc = "免评自动放行"
        filing_done = 1
        bp_type, bp_val = "IMMEDIATE", "立即生效"
        action = "ECN_AUTO_EXEMPT"
        detail = f"{review_no} ({src_no}) 未命中一致性受控目录，秒级免评放行并回调 PLM (RULE-005)"
    else:
        status = "PendingAssessment"
        approval_doc = ""
        filing_done = 0
        bp_type, bp_val = "", ""
        action = "ECN_INTERCEPTED"
        detail = f"{review_no} ({src_no}) 命中受控法规域 {domains}，已前置拦截进入法规评估"

    conn.execute(
        """INSERT INTO cop_ecn_review(
            review_no, source_ecn_no, source_type, title, affected_config, old_part, new_part,
            new_supplier_code, impacted_domains_json, initiator_id, initiator_name, approver_id,
            status, approval_doc_no, filing_completed, breakpoint_type, breakpoint_value, created_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            review_no, src_no, src_type, title, affected_config, old_part, new_part,
            new_sup, json.dumps(domains), initiator_id, initiator_name,
            "SYSTEM" if status == "Exempted" else "",
            status, approval_doc, filing_done, bp_type, bp_val, now_iso(),
        ),
    )
    write_audit(conn, user, action, detail, terminal="API-001", after_obj={"review_no": review_no, "status": status, "domains": domains})
    conn.commit()
    return 200, {"review_no": review_no, "status": status, "impacted_domains": domains}


def assess_ecn(conn: sqlite3.Connection, user: dict, review_no: str, body: dict) -> dict:
    ecn = conn.execute("SELECT * FROM cop_ecn_review WHERE review_no = ?", (review_no,)).fetchone()
    if not ecn:
        raise ApiError(404, "NOT_FOUND", f"未找到 ECN 评估单 {review_no}")

    # RULE-006: Separation of Duties (SoD)
    if user["user_id"] == ecn["initiator_id"]:
        write_audit(conn, user, "SOD_VIOLATION_BLOCKED", f"RULE-006 拦截：发起人 {user['display_name']} 企图自批 {review_no}")
        conn.commit()
        raise ApiError(403, "RULE_006_SOD_VIOLATION", "RULE-006 职责分离拦截 (SoD)：ECN 发起人严禁自批法规合规结论！")

    require_perm(user, "ecn:assess", "仅 R1 法规认证工程师可执行 ECN 合规影响评估")
    if ecn["status"] != "PendingAssessment":
        raise ApiError(422, "INVALID_STATE", f"当前状态 {ecn['status']} 不可执行评估")

    decision = (body.get("decision") or "NEED_FILING").strip().upper()
    if decision == "NEED_FILING":
        new_status, filing_done = "FilingInProgress", 0
    elif decision == "NO_IMPACT":
        new_status, filing_done = "BreakpointReady", 1
    elif decision == "REJECT":
        new_status, filing_done = "Rejected", 0
    else:
        raise ApiError(422, "INVALID_DECISION", "decision 须为 NEED_FILING / NO_IMPACT / REJECT")

    conn.execute(
        "UPDATE cop_ecn_review SET status=?, filing_completed=?, approver_id=? WHERE review_no=?",
        (new_status, filing_done, user["user_id"], review_no),
    )
    write_audit(conn, user, "ECN_ASSESSED", f"{review_no} 法规评估结论 {decision} -> 状态 {new_status}")
    conn.commit()
    return {"review_no": review_no, "status": new_status}


def upload_ecn_filing(conn: sqlite3.Connection, user: dict, review_no: str, body: dict) -> dict:
    require_perm(user, "ecn:filing", "仅 R1 法规认证工程师可上传核验官方批复文号")
    ecn = conn.execute("SELECT * FROM cop_ecn_review WHERE review_no = ?", (review_no,)).fetchone()
    if not ecn:
        raise ApiError(404, "NOT_FOUND", f"未找到评估单 {review_no}")
    if ecn["status"] != "FilingInProgress":
        raise ApiError(422, "INVALID_STATE", f"当前状态 {ecn['status']} 无需上传扩项批复")
    doc_no = (body.get("approval_doc_no") or "").strip()
    if not doc_no:
        raise ApiError(422, "MISSING_APPROVAL_DOC", "必须填写官方公告扩展/3C/环保批复文号")

    conn.execute(
        "UPDATE cop_ecn_review SET approval_doc_no=?, filing_completed=1, status='BreakpointReady', approver_id=? WHERE review_no=?",
        (doc_no, user["user_id"], review_no),
    )
    write_audit(conn, user, "ECN_FILING_UPLOADED", f"{review_no} 上传并核验官方批复文号 {doc_no}，状态转为 BreakpointReady")
    conn.commit()
    return {"review_no": review_no, "approval_doc_no": doc_no, "status": "BreakpointReady"}


def release_ecn_breakpoint(conn: sqlite3.Connection, user: dict, review_no: str, body: dict) -> dict:
    require_perm(user, "ecn:breakpoint", "仅 R1 法规工程师或 R3 基地质量总监可设定断点放行")
    ecn = conn.execute("SELECT * FROM cop_ecn_review WHERE review_no = ?", (review_no,)).fetchone()
    if not ecn:
        raise ApiError(404, "NOT_FOUND", f"未找到评估单 {review_no}")
    if user["user_id"] == ecn["initiator_id"]:
        raise ApiError(403, "RULE_006_SOD_VIOLATION", "职责分离冲突：发起人不可自行放行断点")

    # RULE-007: Hard block premature release before filing approved
    if ecn["status"] != "BreakpointReady" or not ecn["filing_completed"]:
        write_audit(conn, user, "ECN_PREMATURE_RELEASE_BLOCKED", f"RULE-007 硬拦截：{review_no} 处于 {ecn['status']} 且报备未闭环，禁止写入 MES 白名单")
        conn.commit()
        raise ApiError(422, "RULE_007_FILING_INCOMPLETE", f"RULE-007 硬拦截：评估单 {review_no} 存在未完成的强制法规扩项报备，严禁未批先装！")

    bp_type = (body.get("breakpoint_type") or "BY_VIN").strip().upper()
    bp_val = (body.get("breakpoint_value") or "").strip()
    esign_token = (body.get("esign_token") or "").strip()
    if bp_type not in ("BY_VIN", "BY_DATE") or not bp_val or not esign_token:
        raise ApiError(422, "VALIDATION_ERROR", "必须指定 breakpoint_type(BY_VIN/BY_DATE)、breakpoint_value 与电子签名 esign_token")

    conn.execute(
        "UPDATE cop_ecn_review SET breakpoint_type=?, breakpoint_value=?, status='ActiveInMES' WHERE review_no=?",
        (bp_type, bp_val, review_no),
    )

    # Write new compliant part into MES whitelist
    cnt = conn.execute("SELECT COUNT(*) AS c FROM cop_controlled_part").fetchone()["c"]
    wl_id = f"WL-{cnt + 1:02d}"
    domains = json.loads(ecn["impacted_domains_json"] or "[]")
    cat = domains[0] if domains else "CCC_B"
    conn.execute(
        """INSERT INTO cop_controlled_part(
            id, config_code, control_category, part_no, part_name, supplier_code, ccc_cert_no,
            breakpoint_type, breakpoint_value, whitelist_status, is_unique_sn
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (wl_id, ecn["affected_config"], cat, ecn["new_part"], f"{ecn['new_part']} (ECN放行件)",
         ecn["new_supplier_code"] or "S045", "2024011208550912", bp_type, bp_val, "ACTIVE", 0),
    )

    # RULE-014: Enable tightened EOL inspection for vehicles of this config
    conn.execute(
        "UPDATE cop_vehicle_profile SET ecn_tightened = 1 WHERE config_code = ? AND cop_status IN ('InAssembly', 'PendingEOL')",
        (ecn["affected_config"],),
    )
    wl_ver = bump_whitelist_version(conn)
    write_audit(
        conn, user, "ECN_BREAKPOINT_RELEASED",
        f"{review_no} 电签放行断点 {bp_type}:{bp_val}，写入白名单 {wl_id} (v{wl_ver})，激活连续20台EOL加严核查(RULE-014)",
        after_obj={"whitelist_id": wl_id, "whitelist_version": wl_ver, "breakpoint": f"{bp_type}:{bp_val}"},
    )
    conn.commit()
    return {"review_no": review_no, "status": "ActiveInMES", "whitelist_id": wl_id, "whitelist_version": wl_ver}


def rollback_ecn_breakpoint(conn: sqlite3.Connection, user: dict, review_no: str) -> dict:
    require_perm(user, "ecn:breakpoint", "仅 R1 或 R3 可执行断点紧急回退")
    ecn = conn.execute("SELECT * FROM cop_ecn_review WHERE review_no = ?", (review_no,)).fetchone()
    if not ecn or ecn["status"] != "ActiveInMES":
        raise ApiError(422, "INVALID_STATE", "仅已生效(ActiveInMES)的断点允许执行紧急回退")
    conn.execute("UPDATE cop_ecn_review SET status = 'RolledBack' WHERE review_no = ?", (review_no,))
    conn.execute("UPDATE cop_controlled_part SET whitelist_status = 'ROLLED_BACK' WHERE part_no = ? AND config_code = ?",
                 (ecn["new_part"], ecn["affected_config"]))
    wl_ver = bump_whitelist_version(conn)
    write_audit(conn, user, "ECN_BREAKPOINT_ROLLBACK", f"EX-02 紧急回退：{review_no} 新件 {ecn['new_part']} 已移出 MES 白名单 (v{wl_ver})，历史VIN追溯快照保持不变")
    conn.commit()
    return {"review_no": review_no, "status": "RolledBack", "whitelist_version": wl_ver}


# ==================== FR-005, FR-006, FR-007: Workshop Verify & Line-Off ====================
def verify_workshop_part(conn: sqlite3.Connection, user: dict, body: dict) -> Tuple[int, dict]:
    vin = (body.get("vin") or "").strip()
    station = (body.get("station_code") or "GA-L1-ST08").strip()
    part_no = (body.get("part_no") or "").strip()
    supplier_code = (body.get("supplier_code") or "").strip()
    barcode = (body.get("part_barcode") or "").strip()
    lot_no = (body.get("lot_no") or "LOT-20261209").strip()
    scan_seq = str(body.get("scan_seq") or "1").strip()
    is_offline = 1 if body.get("is_offline_capture") else 0

    if not all([vin, part_no, supplier_code, barcode]):
        raise ApiError(422, "VALIDATION_ERROR", "vin, part_no, supplier_code, part_barcode 为必填项")

    # RULE-010: Idempotency check
    idem_key = f"part-verify:{vin}:{station}:{barcode}:{scan_seq}"
    cached = check_idempotency(conn, idem_key)
    if cached:
        code, payload = cached
        payload["idempotent_replay"] = True
        return code, payload

    veh = conn.execute("SELECT * FROM cop_vehicle_profile WHERE vin = ?", (vin,)).fetchone()
    if not veh:
        raise ApiError(404, "VIN_NOT_FOUND", f"未找到车辆档案 {vin}")
    assert_plant_access(user, veh["plant_code"])

    # RULE-009: Unique SN cross-vehicle reuse protection (409 Conflict)
    dup_sn = conn.execute(
        "SELECT vin FROM cop_vehicle_part_trace WHERE part_barcode = ? AND install_status = 'ACTIVE' AND vin != ?",
        (barcode, vin),
    ).fetchone()
    if dup_sn:
        conn.execute("UPDATE cop_vehicle_profile SET cop_status = 'AssemblyBlocked' WHERE vin = ?", (vin,))
        write_audit(conn, user, "HMI_SN_CONFLICT_409", f"RULE-009 拦截：{vin} 扫描条码 {barcode} 已有效绑定至他车 {dup_sn['vin']}", terminal=station)
        conn.commit()
        raise ApiError(409, "RULE_009_SN_REUSE", f"RULE-009 序列号跨车复用拦截 (409)：条码 {barcode} 已绑定至车辆 {dup_sn['vin']}", {"bound_vin": dup_sn["vin"]})

    # Whitelist match
    wl = conn.execute(
        "SELECT * FROM cop_controlled_part WHERE config_code = ? AND part_no = ? AND supplier_code = ?",
        (veh["config_code"], part_no, supplier_code),
    ).fetchone()
    if not wl:
        conn.execute("UPDATE cop_vehicle_profile SET cop_status = 'AssemblyBlocked' WHERE vin = ?", (vin,))
        res = {"result": "BLOCK", "reason_code": "NOT_IN_WHITELIST", "detail": f"物料 {part_no}({supplier_code}) 不在配置 {veh['config_code']} 生效白名单中"}
        write_audit(conn, user, "HMI_PART_BLOCK", f"{vin} 防错拦截：{res['detail']}", terminal=station)
        conn.commit()
        return 200, res

    # Certificate validity check (RULE-003)
    cert = conn.execute("SELECT * FROM cop_ccc_certificate WHERE ccc_cert_no = ?", (wl["ccc_cert_no"],)).fetchone()
    if wl["whitelist_status"] != "ACTIVE" or (cert and cert["cert_status"] in ("Suspended", "Revoked", "Expired")):
        conn.execute("UPDATE cop_vehicle_profile SET cop_status = 'AssemblyBlocked' WHERE vin = ?", (vin,))
        res = {
            "result": "BLOCK",
            "reason_code": "INVALID_3C_CERT",
            "detail": f"零件 {wl['part_name']} 关联 3C 证书 {wl['ccc_cert_no']} 已失效/暂停 ({cert['cert_status'] if cert else wl['whitelist_status']})",
        }
        write_audit(conn, user, "HMI_CERT_INVALID_BLOCK", f"{vin} 证书失效拦截：{res['detail']}", terminal=station)
        conn.commit()
        return 200, res

    # PASS: Record trace
    conn.execute(
        """INSERT INTO cop_vehicle_part_trace(
            vin, station_code, part_no, part_name, supplier_code, part_barcode, lot_no, ccc_cert_no,
            install_status, is_offline_capture, captured_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (vin, station, part_no, wl["part_name"], supplier_code, barcode, lot_no, wl["ccc_cert_no"], "ACTIVE", is_offline, now_iso()),
    )
    if veh["cop_status"] == "AssemblyBlocked":
        conn.execute("UPDATE cop_vehicle_profile SET cop_status = 'PendingEOL' WHERE vin = ?", (vin,))

    res = {
        "result": "PASS",
        "reason_code": "OK",
        "detail": f"关键件 {wl['part_name']}({part_no}) 与 3C 证书 {wl['ccc_cert_no']} 核验通过",
        "is_offline_capture": bool(is_offline),
    }
    save_idempotency(conn, idem_key, "/api/v1/workshop/part-verify", 200, res)
    write_audit(conn, user, "HMI_PART_PASS", f"{vin} 扫码 {part_no}({barcode}) 防错通过 (offline={is_offline})", terminal=station)
    conn.commit()
    return 200, res


def verify_workshop_ecu(conn: sqlite3.Connection, user: dict, body: dict) -> dict:
    vin = (body.get("vin") or "").strip()
    ecu_list = body.get("ecu_list") or []
    if not vin or not isinstance(ecu_list, list):
        raise ApiError(422, "VALIDATION_ERROR", "vin 与 ecu_list[] 为必填项")

    veh = conn.execute("SELECT * FROM cop_vehicle_profile WHERE vin = ?", (vin,)).fetchone()
    if not veh:
        raise ApiError(404, "VIN_NOT_FOUND", f"未找到车辆档案 {vin}")
    assert_plant_access(user, veh["plant_code"])

    specs = conn.execute("SELECT * FROM cop_ecu_baseline WHERE config_code = ?", (veh["config_code"],)).fetchall()
    reported_map = {str(item.get("ecu_code", "")).upper(): item for item in ecu_list}

    missing = []
    diffs = []
    for sp in specs:
        code = sp["ecu_code"].upper()
        if sp["is_mandatory"] and code not in reported_map:
            missing.append(code)
            continue
        if code in reported_map:
            rep = reported_map[code]
            if str(rep.get("cvn", "")).upper() != sp["cvn"].upper() or (rep.get("calid") and str(rep.get("calid")) != sp["calid"]):
                diffs.append({"ecu_code": code, "expected_cvn": sp["cvn"], "actual_cvn": rep.get("cvn"), "expected_calid": sp["calid"], "actual_calid": rep.get("calid")})

    if missing:
        conn.execute("UPDATE cop_vehicle_profile SET ecu_ok=0, ecu_detail=?, cop_status='AssemblyBlocked', gate_token_valid=0 WHERE vin=?",
                     (f"必检控制器缺失: {', '.join(missing)}", vin))
        write_audit(conn, user, "HMI_ECU_MISSING", f"RULE-011 拦截：{vin} 缺少必检控制器 {missing}", terminal="EOL-FLASH-01")
        conn.commit()
        raise ApiError(422, "RULE_011_MISSING_ECU", f"RULE-011 拦截：缺少必检控制器 {', '.join(missing)}", {"missing_ecus": missing})

    if diffs:
        summary = "; ".join(f"{d['ecu_code']} CVN({d['actual_cvn']}≠{d['expected_cvn']})" for d in diffs)
        conn.execute("UPDATE cop_vehicle_profile SET ecu_ok=0, ecu_detail=?, cop_status='AssemblyBlocked', gate_token_valid=0 WHERE vin=?",
                     (summary, vin))
        write_audit(conn, user, "HMI_ECU_BLOCK", f"{vin} ECU 版本比对失败: {summary}", terminal="EOL-FLASH-01")
        conn.commit()
        return {"result": "BLOCK", "diff_ecus": diffs, "detail": summary}

    summary = " / ".join(f"{sp['ecu_code']}({sp['cvn']})✓" for sp in specs)
    next_status = "PendingEOL" if veh["cop_status"] in ("InAssembly", "AssemblyBlocked") else veh["cop_status"]
    conn.execute("UPDATE cop_vehicle_profile SET ecu_ok=1, ecu_detail=?, cop_status=? WHERE vin=?", (summary, next_status, vin))
    write_audit(conn, user, "HMI_ECU_PASS", f"{vin} 全量必检 ECU CALID/CVN 核验通过: {summary}", terminal="EOL-FLASH-01")
    conn.commit()
    return {"result": "PASS", "diff_ecus": [], "detail": summary}


def authorize_controlled_lineoff(conn: sqlite3.Connection, user: dict, body: dict) -> dict:
    require_perm(user, "workshop:controlled_lineoff", "权限拒绝 (403)：仅 R3 质量主管或授权 R4 工程师可批准「带病下线」")
    vin = (body.get("vin") or "").strip()
    station = (body.get("station_code") or "GA-L1-ST08").strip()
    reason = (body.get("reason_code") or "工位缺合规批次件，先流转至下线返修区更换").strip()
    rework_zone = (body.get("rework_zone") or "总装返修区 R-02").strip()
    esign = (body.get("esign_token") or "").strip()
    part_to_replace = (body.get("part_to_replace") or "BAT-768-LFP01").strip()

    if not vin or not esign:
        raise ApiError(422, "VALIDATION_ERROR", "vin 与电子签名 esign_token 为必填项")

    veh = conn.execute("SELECT * FROM cop_vehicle_profile WHERE vin = ?", (vin,)).fetchone()
    if not veh:
        raise ApiError(404, "VIN_NOT_FOUND", f"未找到车辆 {vin}")
    assert_plant_access(user, veh["plant_code"])

    # RULE-012: Always force HOLD + revoke gate token
    lock_id = f"HOLD-LO-{uuid.uuid4().hex[:6].upper()}"
    conn.execute(
        """INSERT INTO cop_vehicle_hold_locks(
            lock_id, vin, source, reason, part_to_replace, containment_no, status, created_at
        ) VALUES (?,?,?,?,?,?,?,?)""",
        (lock_id, vin, "车间带病下线", reason, part_to_replace, "", "OPEN", now_iso()),
    )
    new_locks = int(veh["active_hold_count"]) + 1
    conn.execute(
        "UPDATE cop_vehicle_profile SET cop_status='Held', active_hold_count=?, location=?, gate_token_valid=0 WHERE vin=?",
        (new_locks, rework_zone, vin),
    )
    write_audit(
        conn, user, "CONTROLLED_LINEOFF_HOLD",
        f"RULE-012 授权 {vin} 带病下线，自动绑定扣车锁 {lock_id}(当前锁数 {new_locks}) 并路由 {rework_zone}",
        terminal=station,
    )
    conn.commit()
    return {"vin": vin, "hold_lock_id": lock_id, "cop_status": "Held", "active_hold_count": new_locks, "rework_zone": rework_zone}


# ==================== FR-008 & FR-009: EOL Inspection & Rework Unlock ====================
def submit_eol_inspection(conn: sqlite3.Connection, user: dict, body: dict) -> dict:
    require_perm(user, "eol:inspect", "仅 R6 下线核查员或 R4 COP 工程师可提交下线一致性点检")
    vin = (body.get("vin") or "").strip()
    items = body.get("items") or []
    is_offline = 1 if body.get("is_offline_capture") else 0
    captured_at = (body.get("captured_at") or now_iso()).strip()

    if not vin or not items:
        raise ApiError(422, "VALIDATION_ERROR", "vin 与 items[] 为必填项")

    veh = conn.execute("SELECT * FROM cop_vehicle_profile WHERE vin = ?", (vin,)).fetchone()
    if not veh:
        raise ApiError(404, "VIN_NOT_FOUND", f"未找到车辆 {vin}")
    assert_plant_access(user, veh["plant_code"])

    failed = [i for i in items if str(i.get("result", "")).upper() == "FAIL"]
    # RULE-013: Failed items MUST include watermark photo
    for f in failed:
        photos = f.get("photos") or []
        if not photos:
            raise ApiError(422, "RULE_013_PHOTO_REQUIRED", f"RULE-013 拦截：不合格项「{f.get('name') or f.get('item_code')}」必须上传至少 1 张带防伪水印现场照片！")

    total_photos = sum(len(i.get("photos") or []) for i in items)
    overall = "FAIL" if failed else "PASS"

    conn.execute(
        """INSERT INTO cop_eol_inspection(
            vin, inspector_id, overall_result, items_json, is_offline_capture, captured_at, synced_at
        ) VALUES (?,?,?,?,?,?,?)""",
        (vin, user["user_id"], overall, json.dumps(items, ensure_ascii=False), is_offline, captured_at, now_iso()),
    )

    hold_lock_id = None
    if failed:
        hold_lock_id = f"HOLD-EOL-{uuid.uuid4().hex[:6].upper()}"
        reason = "; ".join(f"{f.get('name') or f.get('item_code')}({f.get('defect_code', 'DEF')})" for f in failed)
        conn.execute(
            """INSERT INTO cop_vehicle_hold_locks(
                lock_id, vin, source, reason, part_to_replace, containment_no, status, created_at
            ) VALUES (?,?,?,?,?,?,?,?)""",
            (hold_lock_id, vin, "下线EOL点检", reason, failed[0].get("part_no", "LMP-HL-90210"), "", "OPEN", now_iso()),
        )
        new_locks = int(veh["active_hold_count"]) + 1
        conn.execute(
            "UPDATE cop_vehicle_profile SET eol_status='FAIL', eol_photos=eol_photos+?, cop_status='Held', active_hold_count=?, location='返修隔离区', gate_token_valid=0 WHERE vin=?",
            (max(1, total_photos), new_locks, vin),
        )
        write_audit(conn, user, "EOL_FAIL_HOLD", f"{vin} 下线核查不合格(offline={is_offline})，一键扣车 {hold_lock_id}: {reason}", terminal="EOL-TAB-02")
    else:
        next_status = "EOLPassed" if int(veh["active_hold_count"]) == 0 else "Held"
        conn.execute(
            "UPDATE cop_vehicle_profile SET eol_status='PASS', eol_photos=eol_photos+?, cop_status=?, location='厂内在库未发证' WHERE vin=?",
            (max(1, total_photos), next_status, vin),
        )
        write_audit(conn, user, "EOL_PASS", f"{vin} 下线实车核查全项通过(offline={is_offline}, captured_at={captured_at})", terminal="EOL-TAB-02")

    conn.commit()
    return {
        "vin": vin,
        "overall_result": overall,
        "hold_lock_id": hold_lock_id,
        "is_offline_capture": bool(is_offline),
        "captured_at": captured_at,
    }


def unlock_hold(conn: sqlite3.Connection, user: dict, lock_id: str, body: dict) -> dict:
    require_perm(user, "eol:unlock", "权限拒绝 (403)：仅 R3 基地质量经理或 R4 质量工程师可复检解锁扣车")
    lk = conn.execute("SELECT * FROM cop_vehicle_hold_locks WHERE lock_id = ?", (lock_id,)).fetchone()
    if not lk:
        raise ApiError(404, "NOT_FOUND", f"未找到扣车锁 {lock_id}")
    if lk["status"] != "OPEN":
        raise ApiError(409, "ALREADY_UNLOCKED", f"扣车锁 {lock_id} 已解除")

    veh = conn.execute("SELECT * FROM cop_vehicle_profile WHERE vin = ?", (lk["vin"],)).fetchone()
    assert_plant_access(user, veh["plant_code"])

    new_barcode = (body.get("new_part_barcode") or "").strip()
    verify_photos = body.get("rework_verify_photos") or []
    if not verify_photos:
        raise ApiError(422, "MISSING_VERIFY_PHOTO", "解锁前必须上传至少 1 张返修复检照片")

    # RULE-015: Preserve full replaced part lineage (old -> REPLACED, new -> ACTIVE)
    if lk["part_to_replace"]:
        old_p = conn.execute(
            "SELECT * FROM cop_vehicle_part_trace WHERE vin = ? AND part_no = ? AND install_status = 'ACTIVE' ORDER BY id DESC LIMIT 1",
            (lk["vin"], lk["part_to_replace"]),
        ).fetchone()
        if old_p:
            conn.execute("UPDATE cop_vehicle_part_trace SET install_status = 'REPLACED' WHERE id = ?", (old_p["id"],))
            repl_code = new_barcode or (old_p["part_barcode"] + "-NEW1")
            conn.execute(
                """INSERT INTO cop_vehicle_part_trace(
                    vin, station_code, part_no, part_name, supplier_code, part_barcode, lot_no, ccc_cert_no,
                    install_status, is_offline_capture, captured_at
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (old_p["vin"], "REWORK-01", old_p["part_no"], old_p["part_name"], old_p["supplier_code"],
                 repl_code, old_p["lot_no"], old_p["ccc_cert_no"], "ACTIVE", 0, now_iso()),
            )

    conn.execute(
        "UPDATE cop_vehicle_hold_locks SET status='CLOSED', released_at=?, released_by=? WHERE lock_id=?",
        (now_iso(), user["user_id"], lock_id),
    )

    # EX-10: Recalculate remaining open locks! Only UNHOLD when active_hold_count == 0
    rem = conn.execute(
        "SELECT COUNT(*) AS c FROM cop_vehicle_hold_locks WHERE vin = ? AND status = 'OPEN'",
        (lk["vin"],),
    ).fetchone()["c"]
    if rem == 0:
        next_status = "EOLPassed"
        loc = "厂内在库未发证"
        conn.execute(
            "UPDATE cop_vehicle_profile SET active_hold_count=0, cop_status=?, eol_status='PASS', location=? WHERE vin=?",
            (next_status, loc, lk["vin"]),
        )
        write_audit(conn, user, "HOLD_UNLOCKED_COMPLETE", f"{lk['vin']} 解除锁 {lock_id}，剩余锁 0，向 MES 下发 UNHOLD 并保留换件谱系(RULE-015)", terminal="EOL-TAB-02")
    else:
        next_status = "Held"
        conn.execute("UPDATE cop_vehicle_profile SET active_hold_count=?, cop_status='Held' WHERE vin=?", (rem, lk["vin"]))
        write_audit(conn, user, "HOLD_PARTIAL_UNLOCK", f"EX-10 多锁保护：{lk['vin']} 解除锁 {lock_id}，仍有 {rem} 把其他锁未解，维持 Held", terminal="EOL-TAB-02")

    conn.commit()
    return {"vin": lk["vin"], "lock_id": lock_id, "remaining_hold_count": rem, "cop_status": next_status}


# ==================== FR-010 & FR-011: Cert Four-Gate, Special Release & Void ====================
def evaluate_four_gates(conn: sqlite3.Connection, veh: sqlite3.Row) -> dict:
    # Gate 1: Status & Hold & EOL
    g1_ok = int(veh["active_hold_count"]) == 0 and veh["cop_status"] not in ("Held", "AssemblyBlocked") and veh["eol_status"] == "PASS"
    # Gate 2: Active parts & 3C cert validity
    active_parts = conn.execute(
        "SELECT * FROM cop_vehicle_part_trace WHERE vin = ? AND install_status = 'ACTIVE'",
        (veh["vin"],),
    ).fetchall()
    bad_certs = []
    for p in active_parts:
        c = conn.execute("SELECT cert_status FROM cop_ccc_certificate WHERE ccc_cert_no = ?", (p["ccc_cert_no"],)).fetchone()
        if c and c["cert_status"] in ("Suspended", "Revoked", "Expired"):
            bad_certs.append(f"{p['part_name']}({p['ccc_cert_no']}:{c['cert_status']})")
    g2_ok = len(bad_certs) == 0
    # Gate 3: ECU CALID/CVN
    g3_ok = int(veh["ecu_ok"]) == 1
    # Gate 4: Non-redline auxiliary params
    g4_ok = not bool(veh["non_redline_note"])

    diffs = []
    if not g1_ok:
        diffs.append({"gate": "G1", "redline": True, "detail": f"活跃扣车锁 {veh['active_hold_count']} 把或 EOL 未通过({veh['eol_status']})"})
    if not g2_ok:
        diffs.append({"gate": "G2", "redline": True, "detail": f"实装关键件 3C 证书失效: {', '.join(bad_certs)}"})
    if not g3_ok:
        diffs.append({"gate": "G3", "redline": True, "detail": f"ECU 版本不符: {veh['ecu_detail']}"})
    if not g4_ok:
        diffs.append({"gate": "G4", "redline": False, "detail": veh["non_redline_note"]})

    is_redline = any(d["redline"] for d in diffs)
    all_pass = len(diffs) == 0
    return {
        "g1": g1_ok, "g2": g2_ok, "g3": g3_ok, "g4": g4_ok,
        "all_pass": all_pass, "is_redline": is_redline, "diffs": diffs,
    }


def verify_cert_gate(conn: sqlite3.Connection, user: dict, body: dict) -> dict:
    vins = body.get("vins") or []
    if not vins:
        raise ApiError(422, "VALIDATION_ERROR", "vins[] 不能为空")
    results = []
    for vin in vins:
        veh = conn.execute("SELECT * FROM cop_vehicle_profile WHERE vin = ?", (vin,)).fetchone()
        if not veh:
            results.append({"vin": vin, "gate_result": "NOT_FOUND", "diffs": []})
            continue
        assert_plant_access(user, veh["plant_code"])
        ev = evaluate_four_gates(conn, veh)
        log_no = f"GATE-{uuid.uuid4().hex[:8].upper()}"

        if ev["all_pass"]:
            token = f"GT-{uuid.uuid4().hex[:10].upper()}"
            exp = (datetime.now(timezone.utc).astimezone() + timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S")
            conn.execute(
                "UPDATE cop_vehicle_profile SET gate_token=?, gate_token_expires_at=?, gate_token_valid=1, cert_status='ReadyToPrint' WHERE vin=?",
                (token, exp, vin),
            )
            gate_res = "PASS"
        else:
            token = ""
            gate_res = "REDLINE_BLOCK" if ev["is_redline"] else "NON_REDLINE_BLOCK"
            conn.execute(
                "UPDATE cop_vehicle_profile SET gate_token='', gate_token_valid=0, cert_status='Blocked', cop_status=CASE WHEN cop_status='Held' THEN 'Held' ELSE 'CertBlocked' END WHERE vin=?",
                (vin,),
            )

        conn.execute(
            """INSERT INTO cop_cert_gate_log(
                gate_log_no, vin, gate_result, is_redline, diffs_json, gate_token, cert_no, operator_id, created_at
            ) VALUES (?,?,?,?,?,?,?,?,?)""",
            (log_no, vin, gate_res, 1 if ev["is_redline"] else 0, json.dumps(ev["diffs"], ensure_ascii=False), token, "", user["user_id"], now_iso()),
        )
        write_audit(conn, user, f"CERT_GATE_{gate_res}", f"{vin} 四重校核结果 {gate_res} (log={log_no})")
        results.append({
            "vin": vin, "gate_log_no": log_no, "gate_result": gate_res,
            "is_redline": ev["is_redline"], "gate_token": token, "diffs": ev["diffs"],
        })
    conn.commit()
    return {"results": results}


def confirm_cert_print(conn: sqlite3.Connection, user: dict, body: dict) -> dict:
    vin = (body.get("vin") or "").strip()
    token = (body.get("gate_token") or "").strip()
    veh = conn.execute("SELECT * FROM cop_vehicle_profile WHERE vin = ?", (vin,)).fetchone()
    if not veh:
        raise ApiError(404, "VIN_NOT_FOUND", f"未找到车辆 {vin}")
    assert_plant_access(user, veh["plant_code"])

    # RULE-016: Secondary verification before final print/upload
    if not token or veh["gate_token"] != token or int(veh["gate_token_valid"]) != 1:
        raise ApiError(422, "RULE_016_TOKEN_INVALID", "RULE-016 二次复核拦截：发证令牌无效、已过期或因突发性扣车/证书失效被作废！")
    ev = evaluate_four_gates(conn, veh)
    if not ev["all_pass"] and veh["cert_status"] != "SpecialApproved":
        conn.execute("UPDATE cop_vehicle_profile SET gate_token_valid=0 WHERE vin=?", (vin,))
        conn.commit()
        raise ApiError(422, "RULE_016_RECHECK_FAILED", "RULE-016 二次复核拦截：发证瞬间检测到新的合规差异，令牌已作废！")

    cert_no = f"WDC20261209{uuid.uuid4().hex[:6].upper()}"
    conn.execute(
        "UPDATE cop_vehicle_profile SET cop_status='CertReleased', cert_status='Issued', cert_no=?, gate_token_valid=0, location='已发证未发运' WHERE vin=?",
        (cert_no, vin),
    )
    write_audit(conn, user, "CERT_PRINTED", f"{vin} 凭一次性令牌 {token} 完成合格证({cert_no})及环保随车清单打印")
    conn.commit()
    return {"vin": vin, "cert_no": cert_no, "cop_status": "CertReleased"}


def special_release_cert(conn: sqlite3.Connection, user: dict, body: dict) -> dict:
    vin = (body.get("vin") or "").strip()
    reason = (body.get("reason") or "").strip()
    esign = (body.get("director_esign_token") or "").strip()
    veh = conn.execute("SELECT * FROM cop_vehicle_profile WHERE vin = ?", (vin,)).fetchone()
    if not veh:
        raise ApiError(404, "VIN_NOT_FOUND", f"未找到车辆 {vin}")
    assert_plant_access(user, veh["plant_code"])

    ev = evaluate_four_gates(conn, veh)
    # RULE-017 / RULE-018: Redline is permanently forbidden for ALL roles!
    if ev["is_redline"]:
        write_audit(conn, user, "REDLINE_SPECIAL_RELEASE_DENIED", f"RULE-017/018 永久禁令：拒绝 {user['role_code']} 对红线车 {vin} 发起特批")
        conn.commit()
        raise ApiError(403, "RULE_017_REDLINE_FORBIDDEN", "RULE-017/018 法规红线永久禁令 (403)：涉及 3C 失效/ECU 不符/活跃扣车等红线项，任何级别角色均严禁特批！")

    require_perm(user, "cert:special_release", "权限拒绝 (403)：非红线特批仅允许 R3 基地质量总监电子签名审批")
    if not reason or not esign:
        raise ApiError(422, "VALIDATION_ERROR", "必须填写特批理由与总监电子签名口令")

    token = f"GT-SPEC-{uuid.uuid4().hex[:8].upper()}"
    cert_no = f"WDC20261209S{uuid.uuid4().hex[:5].upper()}"
    conn.execute(
        "UPDATE cop_vehicle_profile SET non_redline_note='', gate_token=?, gate_token_valid=0, cert_no=?, cop_status='CertReleased', cert_status='Issued(特批)', location='已发证未发运' WHERE vin=?",
        (token, cert_no, vin),
    )
    cnt = int(get_meta(conn, "special_release_count", "0")) + 1
    set_meta(conn, "special_release_count", str(cnt))
    write_audit(conn, user, "CERT_SPECIAL_RELEASED", f"R3 质量总监电签特批非红线车 {vin} (证号 {cert_no})，特批计数={cnt}，理由：{reason}")
    conn.commit()
    return {"vin": vin, "cert_no": cert_no, "gate_token": token, "special_release_count": cnt}


def void_and_reprint_cert(conn: sqlite3.Connection, user: dict, body: dict) -> dict:
    vin = (body.get("vin") or "").strip()
    void_reason = (body.get("void_reason") or "").strip()
    void_photo = (body.get("void_photo_url") or "").strip()
    veh = conn.execute("SELECT * FROM cop_vehicle_profile WHERE vin = ?", (vin,)).fetchone()
    if not veh:
        raise ApiError(404, "VIN_NOT_FOUND", f"未找到车辆 {vin}")
    assert_plant_access(user, veh["plant_code"])
    if veh["cop_status"] != "CertReleased" or not veh["cert_no"]:
        raise ApiError(422, "INVALID_STATE", "仅已发证(CertReleased)车辆允许发起作废重打")
    if not void_reason or not void_photo:
        raise ApiError(422, "VALIDATION_ERROR", "必须填写作废原因并上传原证剪角销毁照片")

    old_cert = veh["cert_no"]
    conn.execute(
        "UPDATE cop_vehicle_profile SET cop_status='CertVoided', cert_status='Voided', cert_no='', gate_token='', gate_token_valid=0 WHERE vin=?",
        (vin,),
    )
    log_no = f"VOID-{uuid.uuid4().hex[:8].upper()}"
    conn.execute(
        """INSERT INTO cop_cert_gate_log(
            gate_log_no, vin, gate_result, is_redline, diffs_json, gate_token, cert_no, operator_id, created_at
        ) VALUES (?,?,?,?,?,?,?,?,?)""",
        (log_no, vin, "VOIDED", 0, json.dumps([{"old_cert_no": old_cert, "reason": void_reason, "photo": void_photo}], ensure_ascii=False),
         "", old_cert, user["user_id"], now_iso()),
    )
    write_audit(conn, user, "CERT_VOIDED", f"EX-03 合格证软作废红冲：{vin} 原证 {old_cert} 已留痕作废({void_reason})，须重跑四重校核方可重打")
    conn.commit()
    return {"vin": vin, "voided_cert_no": old_cert, "cop_status": "CertVoided"}


# ==================== FR-012 & FR-013: COP Periodic Tests ====================
def list_cop_tests(conn: sqlite3.Connection, user: dict) -> List[dict]:
    if user["plant_code"] == "ALL":
        rows = conn.execute("SELECT * FROM cop_test_plan_task ORDER BY cop_task_no DESC").fetchall()
    else:
        rows = conn.execute("SELECT * FROM cop_test_plan_task WHERE plant_code = ? ORDER BY cop_task_no DESC", (user["plant_code"],)).fetchall()
    return [dict(r) for r in rows]


def generate_cop_plan(conn: sqlite3.Connection, user: dict, body: dict) -> dict:
    require_perm(user, "coptest:manage", "仅 R3/R4 质量人员可触发 COP 抽检计划生成")
    plant = body.get("plant_code") or (user["plant_code"] if user["plant_code"] != "ALL" else "P01")
    period = (body.get("period_month") or "2027-01").strip()
    model = (body.get("announcement_model") or "CQ7000BEV08").strip()
    domain = (body.get("domain") or "3C 整车电磁兼容(EMC)与安全带复测").strip()

    # Idempotency check (TC-034)
    exists = conn.execute(
        "SELECT cop_task_no FROM cop_test_plan_task WHERE announcement_model=? AND domain=? AND period_key=?",
        (model, domain, period),
    ).fetchone()
    if exists:
        return {"created": False, "cop_task_no": exists["cop_task_no"], "idempotent": True}

    sample = conn.execute("SELECT vin FROM cop_vehicle_profile WHERE plant_code = ? ORDER BY vin DESC LIMIT 1", (plant,)).fetchone()
    sample_vin = sample["vin"] if sample else "LSVCA2A1XR2000106"
    cnt = conn.execute("SELECT COUNT(*) AS c FROM cop_test_plan_task").fetchone()["c"]
    task_no = f"COP-TEST-{period.replace('-', '')}-{cnt + 1:03d}"

    conn.execute(
        """INSERT INTO cop_test_plan_task(
            cop_task_no, plant_code, announcement_model, model_name, domain, period_key, trigger_rule,
            sample_vin, lab_name, due_date, metric_name, limit_val, judge
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (task_no, plant, model, "星辰 E7 纯电长续航版", domain, period,
         "周期(6个月)/累计产量(5,000台)先到自动触发", sample_vin, "上海机动车检测认证技术研究中心",
         f"{period}-28", "辐射骚扰峰值 (dBμV/m)", 54.0, "IN_PROGRESS"),
    )
    # RULE-019: Tag vehicle as COP_SAMPLE
    conn.execute("UPDATE cop_vehicle_profile SET is_cop_sample = 1 WHERE vin = ?", (sample_vin,))
    write_audit(conn, user, "COP_PLAN_GENERATED", f"自动生成抽检委托单 {task_no} 并标记样车 {sample_vin} 为 COP_SAMPLE (RULE-019)")
    conn.commit()
    return {"created": True, "cop_task_no": task_no, "sample_vin": sample_vin}


def submit_cop_test_result(conn: sqlite3.Connection, user: dict, task_no: str, body: dict) -> dict:
    task = conn.execute("SELECT * FROM cop_test_plan_task WHERE cop_task_no = ?", (task_no,)).fetchone()
    if not task:
        raise ApiError(404, "NOT_FOUND", f"未找到抽检任务 {task_no}")
    assert_plant_access(user, task["plant_code"])

    report_url = (body.get("report_pdf_url") or "").strip()
    if not report_url:
        raise ApiError(422, "RULE_020_REPORT_REQUIRED", "RULE-020 拦截：关闭归档 COP 试验任务前必须上传盖章 PDF 试验报告！")
    try:
        measured = float(body.get("measured_val"))
    except (TypeError, ValueError):
        raise ApiError(422, "VALIDATION_ERROR", "measured_val 必须为合法数值")

    ratio = round((measured / float(task["limit_val"])) * 100.0, 1)
    if ratio > 100.0:
        judge = "FAIL"
    elif ratio >= 85.0:
        judge = "WARNING_MARGIN"
    else:
        judge = "PASS"

    conn.execute(
        "UPDATE cop_test_plan_task SET measured_val=?, limit_ratio_pct=?, judge=?, report_pdf_url=? WHERE cop_task_no=?",
        (measured, ratio, judge, report_url, task_no),
    )
    write_audit(conn, user, f"COP_TEST_{judge}", f"{task_no} 录入实测值 {measured}/{task['limit_val']} ({ratio}%)，判定 {judge}，报告 {report_url}")
    conn.commit()
    return {"cop_task_no": task_no, "measured_val": measured, "limit_ratio_pct": ratio, "judge": judge, "trigger_containment": judge == "FAIL"}


# ==================== FR-014 & FR-015: Reverse Trace, Containment & 8D ====================
def reverse_trace_and_hold(conn: sqlite3.Connection, user: dict, body: dict) -> dict:
    require_perm(user, "containment:manage", "仅 R3/R4/R8 质量与 SQE 人员可执行批量追溯围堵")
    keyword = (body.get("keyword") or "").strip()
    execute_hold = bool(body.get("execute_hold", False))
    if not keyword:
        raise ApiError(422, "VALIDATION_ERROR", "请输入批次号、料号、供应商代码、3C证书号或公告型号")

    like = f"%{keyword}%"
    rows = conn.execute(
        """SELECT DISTINCT v.* FROM cop_vehicle_profile v
           LEFT JOIN cop_vehicle_part_trace p ON v.vin = p.vin
           WHERE p.lot_no LIKE ? OR p.part_no LIKE ? OR p.ccc_cert_no LIKE ? OR p.supplier_code LIKE ? OR v.announcement_model LIKE ?""",
        (like, like, like, like, like),
    ).fetchall()

    matched = [dict(r) for r in rows]
    groups = {"in_assembly": [], "in_plant_uncert": [], "cert_not_shipped": [], "shipped": []}
    for v in matched:
        loc = v["location"]
        if "离厂" in loc:
            groups["shipped"].append(v["vin"])
        elif v["cop_status"] == "CertReleased":
            groups["cert_not_shipped"].append(v["vin"])
        elif v["cop_status"] in ("InAssembly", "AssemblyBlocked"):
            groups["in_assembly"].append(v["vin"])
        else:
            groups["in_plant_uncert"].append(v["vin"])

    containment_no = None
    if execute_hold and matched:
        cnt = conn.execute("SELECT COUNT(*) AS c FROM cop_containment_8d").fetchone()["c"]
        containment_no = f"COP-8D-20261209-{cnt + 1:03d}"
        in_plant_vins = groups["in_assembly"] + groups["in_plant_uncert"] + groups["cert_not_shipped"]
        for vin in in_plant_vins:
            lock_id = f"HOLD-B-{uuid.uuid4().hex[:6].upper()}"
            conn.execute(
                """INSERT INTO cop_vehicle_hold_locks(
                    lock_id, vin, source, reason, part_to_replace, containment_no, status, created_at
                ) VALUES (?,?,?,?,?,?,?,?)""",
                (lock_id, vin, f"批量围堵 {containment_no}", f"命中围堵条件 [{keyword}]", "", containment_no, "OPEN", now_iso()),
            )
            # EX-10: Increment active_hold_count (multi-lock stacking!) & revoke gate token
            conn.execute(
                "UPDATE cop_vehicle_profile SET cop_status='Held', active_hold_count=active_hold_count+1, gate_token_valid=0 WHERE vin=?",
                (vin,),
            )

        conn.execute(
            "INSERT INTO wms_freeze_queue(plant_code, supplier_code, part_no, lot_no, reason, status, created_at) VALUES (?,?,?,?,?,?,?)",
            (user["plant_code"], "MATCHED", keyword, keyword, f"批量围堵 {containment_no} 库内余料冻结", "SENT", now_iso()),
        )
        d_sum = {
            "D1": "跨部门应急围堵小组已成立",
            "D2": f"按 [{keyword}] 反查命中 {len(matched)} 台车（厂内 {len(in_plant_vins)} 台，离厂 {len(groups['shipped'])} 台）",
            "D3": f"已批量锁定 {len(in_plant_vins)} 台厂内车（多锁叠加）并向 WMS 下发库内冻结",
            "D4": "", "D5": "", "D6": "", "D7": "", "D8": "",
        }
        conn.execute(
            """INSERT INTO cop_containment_8d(
                containment_no, plant_code, title, source, criteria, owner_name, current_d_step, status,
                affected_vins_json, shipped_vins_json, wms_frozen, d_summary_json, created_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (containment_no, user["plant_code"], f"应急批量围堵：命中 [{keyword}] 一致性偏差排查",
             "一键反向追溯批量围堵", keyword, user["display_name"], "D3", "InProgress",
             json.dumps(in_plant_vins), json.dumps(groups["shipped"]), 1, json.dumps(d_sum, ensure_ascii=False), now_iso()),
        )
        write_audit(conn, user, "BATCH_CONTAINMENT_HOLD", f"发起批量围堵 {containment_no}：锁定厂内 {len(in_plant_vins)} 台车并触发 WMS 冻库 (RULE-021)")
        conn.commit()

    return {
        "keyword": keyword,
        "total_matched": len(matched),
        "groups": groups,
        "matched_vehicles": matched,
        "containment_no": containment_no,
    }


def list_containments(conn: sqlite3.Connection) -> List[dict]:
    rows = conn.execute("SELECT * FROM cop_containment_8d ORDER BY created_at DESC").fetchall()
    res = []
    for r in rows:
        item = dict(r)
        aff = json.loads(item.pop("affected_vins_json", "[]"))
        item["affected_vins"] = aff
        item["shipped_vins"] = json.loads(item.pop("shipped_vins_json", "[]"))
        item["d_summary"] = json.loads(item.pop("d_summary_json", "{}"))
        if aff:
            placeholders = ",".join("?" for _ in aff)
            still = conn.execute(
                f"SELECT COUNT(*) AS c FROM cop_vehicle_profile WHERE vin IN ({placeholders}) AND active_hold_count > 0",
                aff,
            ).fetchone()["c"]
        else:
            still = 0
        item["still_held_count"] = still
        res.append(item)
    return res


def update_or_close_8d(conn: sqlite3.Connection, user: dict, containment_no: str, body: dict) -> dict:
    row = conn.execute("SELECT * FROM cop_containment_8d WHERE containment_no = ?", (containment_no,)).fetchone()
    if not row:
        raise ApiError(404, "NOT_FOUND", f"未找到 8D 整改单 {containment_no}")

    action = (body.get("action") or "ADVANCE").strip().upper()
    d_sum = json.loads(row["d_summary_json"] or "{}")
    for k in ("D4", "D5", "D6", "D7", "D8"):
        if k in body and body[k] is not None:
            d_sum[k] = str(body[k]).strip()

    if action == "CLOSE":
        require_perm(user, "8d:close", "仅 R3 基地质量经理可审批关闭 8D 整改单")
        aff = json.loads(row["affected_vins_json"] or "[]")
        still_held = 0
        if aff:
            placeholders = ",".join("?" for _ in aff)
            still_held = conn.execute(
                f"SELECT COUNT(*) AS c FROM cop_vehicle_profile WHERE vin IN ({placeholders}) AND active_hold_count > 0",
                aff,
            ).fetchone()["c"]
        # RULE-022: Block closing 8D if any held VIN remains unresolved or missing D4/D6
        if still_held > 0:
            write_audit(conn, user, "8D_CLOSE_BLOCKED", f"RULE-022 拦截关闭 {containment_no}：仍有 {still_held} 台受影响扣车 VIN 未完成返修解锁")
            conn.commit()
            raise ApiError(422, "RULE_022_HELD_VINS_REMAIN", f"RULE-022 拦截：围堵池仍有 {still_held} 台受影响厂内车辆未完成返修复检解锁，严禁关闭 8D 单！")
        if not d_sum.get("D4") or not d_sum.get("D6"):
            raise ApiError(422, "RULE_022_MISSING_EVIDENCE", "RULE-022 拦截：关闭 8D 单前必须填写 D4 根因分析与 D6 效果验证！")

        conn.execute(
            "UPDATE cop_containment_8d SET current_d_step='D8', status='Closed', d_summary_json=? WHERE containment_no=?",
            (json.dumps(d_sum, ensure_ascii=False), containment_no),
        )
        write_audit(conn, user, "8D_CLOSED", f"8D 整改单 {containment_no} 经 R3 质量经理审批正式关闭")
        conn.commit()
        return {"containment_no": containment_no, "status": "Closed", "current_d_step": "D8"}

    steps = ["D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8"]
    cur_idx = steps.index(row["current_d_step"]) if row["current_d_step"] in steps else 2
    next_step = steps[min(len(steps) - 1, cur_idx + 1)]
    conn.execute(
        "UPDATE cop_containment_8d SET current_d_step=?, d_summary_json=? WHERE containment_no=?",
        (next_step, json.dumps(d_sum, ensure_ascii=False), containment_no),
    )
    write_audit(conn, user, "8D_STEP_ADVANCED", f"8D 整改单 {containment_no} 推进至 {next_step}")
    conn.commit()
    return {"containment_no": containment_no, "status": row["status"], "current_d_step": next_step}


# ==================== FR-016: Dashboard, Vehicles & VIN Audit Dossier ====================
def list_vehicles_with_details(conn: sqlite3.Connection, user: dict, plant_filter: Optional[str] = None) -> List[dict]:
    if user["plant_code"] != "ALL":
        if plant_filter and plant_filter != "ALL" and plant_filter != user["plant_code"]:
            assert_plant_access(user, plant_filter)
        rows = conn.execute("SELECT * FROM cop_vehicle_profile WHERE plant_code = ? ORDER BY vin ASC", (user["plant_code"],)).fetchall()
    elif plant_filter and plant_filter != "ALL":
        rows = conn.execute("SELECT * FROM cop_vehicle_profile WHERE plant_code = ? ORDER BY vin ASC", (plant_filter,)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM cop_vehicle_profile ORDER BY vin ASC").fetchall()

    res = []
    for r in rows:
        v = dict(r)
        v["parts"] = [dict(p) for p in conn.execute("SELECT * FROM cop_vehicle_part_trace WHERE vin = ? ORDER BY id ASC", (v["vin"],)).fetchall()]
        v["hold_locks"] = [dict(l) for l in conn.execute("SELECT * FROM cop_vehicle_hold_locks WHERE vin = ? ORDER BY created_at DESC", (v["vin"],)).fetchall()]
        v["four_gates"] = evaluate_four_gates(conn, r)
        res.append(v)
    return res


def get_dashboard(conn: sqlite3.Connection, user: dict, plant_filter: Optional[str] = None) -> dict:
    vehicles = list_vehicles_with_details(conn, user, plant_filter)
    certs = [dict(r) for r in conn.execute("SELECT * FROM cop_ccc_certificate").fetchall()]
    ecns = list_ecn_reviews(conn)
    tests = list_cop_tests(conn, user)
    containments = list_containments(conn)
    return {
        "plant_scope": user["plant_code"] if user["plant_code"] != "ALL" else (plant_filter or "ALL"),
        "whitelist_version": int(get_meta(conn, "whitelist_version", "2026120904")),
        "special_release_count": int(get_meta(conn, "special_release_count", "0")),
        "kpis": {
            "total_vehicles": len(vehicles),
            "held_vehicles": sum(1 for v in vehicles if int(v["active_hold_count"]) > 0),
            "blocked_vehicles": sum(1 for v in vehicles if v["cop_status"] in ("CertBlocked", "AssemblyBlocked")),
            "cert_alerts": sum(1 for c in certs if c["cert_status"] != "Valid"),
            "cert_suspended": sum(1 for c in certs if c["cert_status"] in ("Suspended", "Revoked", "Expired")),
            "open_ecns": sum(1 for e in ecns if e["status"] in ("PendingAssessment", "FilingInProgress")),
            "cop_tests_total": len(tests),
            "cop_tests_passed": sum(1 for t in tests if t["judge"] in ("PASS", "WARNING_MARGIN")),
            "open_8d": sum(1 for c in containments if c["status"] != "Closed"),
        },
        "vehicles": vehicles,
    }


def export_vin_dossier(conn: sqlite3.Connection, user: dict, vin: str) -> dict:
    veh = conn.execute("SELECT * FROM cop_vehicle_profile WHERE vin = ?", (vin,)).fetchone()
    if not veh:
        raise ApiError(404, "VIN_NOT_FOUND", f"未找到车辆档案 {vin}")
    # RULE-024: Multi-plant isolation
    assert_plant_access(user, veh["plant_code"])

    bl = conn.execute("SELECT * FROM cop_baseline_model WHERE id = ?", (veh["baseline_id"],)).fetchone()
    parts = [dict(p) for p in conn.execute("SELECT * FROM cop_vehicle_part_trace WHERE vin = ? ORDER BY id ASC", (vin,)).fetchall()]
    locks = [dict(l) for l in conn.execute("SELECT * FROM cop_vehicle_hold_locks WHERE vin = ? ORDER BY created_at ASC", (vin,)).fetchall()]
    eols = [dict(e) for e in conn.execute("SELECT * FROM cop_eol_inspection WHERE vin = ? ORDER BY id DESC", (vin,)).fetchall()]
    gates = [dict(g) for g in conn.execute("SELECT * FROM cop_cert_gate_log WHERE vin = ? ORDER BY created_at DESC", (vin,)).fetchall()]
    cop_test = conn.execute("SELECT * FROM cop_test_plan_task WHERE announcement_model = ? ORDER BY cop_task_no DESC LIMIT 1", (veh["announcement_model"],)).fetchone()

    dossier_core = {
        "vin": vin,
        "exported_at": now_iso(),
        "exported_by": user["display_name"],
        "vehicle": dict(veh),
        "baseline": dict(bl) if bl else {},
        "part_lineage": parts,
        "hold_history": locks,
        "eol_inspections": eols,
        "cert_gate_logs": gates,
        "cop_test_report": dict(cop_test) if cop_test else {},
    }
    # RULE-023: SHA-256 tamper-evident integrity digest
    integrity_sha256 = make_sha256(json.dumps(dossier_core, ensure_ascii=False, sort_keys=True))
    dossier_core["integrity_sha256"] = integrity_sha256
    write_audit(conn, user, "EXPORT_VIN_DOSSIER", f"导出单车 {vin} 6环节迎审证据包 ({integrity_sha256[:24]}...)")
    conn.commit()
    return dossier_core


def list_audit_and_integrations(conn: sqlite3.Connection, user: dict) -> dict:
    if user["plant_code"] == "ALL":
        logs = [dict(r) for r in conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT 100").fetchall()]
    else:
        logs = [dict(r) for r in conn.execute("SELECT * FROM audit_logs WHERE plant_code IN (?, 'ALL') ORDER BY id DESC LIMIT 100", (user["plant_code"],)).fetchall()]
    wms = [dict(r) for r in conn.execute("SELECT * FROM wms_freeze_queue ORDER BY id DESC LIMIT 30").fetchall()]
    return {
        "audit_logs": logs,
        "wms_freeze_queue": wms,
        "whitelist_version": int(get_meta(conn, "whitelist_version", "2026120904")),
    }
