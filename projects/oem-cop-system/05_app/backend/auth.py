"""Authentication, RBAC matrix, multi-plant data isolation, SoD, and SHA-256 e-signature."""

import hashlib
import hmac
import secrets
import sqlite3
from typing import Dict, Optional, Set

# In-memory session store (maps token -> user dict)
_SESSIONS: Dict[str, dict] = {}
_HMAC_SECRET = b"oem-cop-system-local-integrity-key-2026"

ROLE_PERMISSIONS: Dict[str, Set[str]] = {
    "R1": {"baseline:write", "ccc:write", "ecn:assess", "ecn:filing", "ecn:breakpoint", "dossier:read", "baseline:secret"},
    "R2": {"ecn:create", "baseline:secret"},
    "R3": {"ecn:breakpoint", "workshop:controlled_lineoff", "eol:unlock", "cert:special_release", "cert:void_approve", "coptest:manage", "containment:manage", "8d:close", "dossier:read"},
    "R4": {"workshop:controlled_lineoff", "eol:inspect", "eol:unlock", "coptest:manage", "containment:manage", "dossier:read"},
    "R5": {"workshop:scan"},
    "R6": {"eol:inspect"},
    "R7": {"cert:gate", "cert:void_request"},
    "R8": {"ccc:write", "coptest:result", "containment:manage"},
}


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str, detail: Optional[dict] = None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.detail = detail or {}


def login_user(conn: sqlite3.Connection, username: str, password: str) -> dict:
    row = conn.execute(
        "SELECT user_id, username, password, display_name, role_code, role_name, plant_code FROM users WHERE username = ?",
        (username,),
    ).fetchone()
    if not row or row["password"] != password:
        raise ApiError(401, "INVALID_CREDENTIALS", "用户名或密码错误")
    user = {
        "user_id": row["user_id"],
        "username": row["username"],
        "display_name": row["display_name"],
        "role_code": row["role_code"],
        "role_name": row["role_name"],
        "plant_code": row["plant_code"],
        "permissions": sorted(ROLE_PERMISSIONS.get(row["role_code"], set())),
    }
    token = secrets.token_hex(24)
    _SESSIONS[token] = user
    return {"token": token, "user": user}


def resolve_user(conn: sqlite3.Connection, token: Optional[str], quick_role: Optional[str] = None) -> dict:
    if token and token in _SESSIONS:
        return _SESSIONS[token]
    # Support quick role/user header for single-click demo & test ergonomics when token not passed
    if quick_role:
        row = conn.execute(
            "SELECT user_id, username, display_name, role_code, role_name, plant_code FROM users WHERE username = ? OR role_code = ? LIMIT 1",
            (quick_role, quick_role),
        ).fetchone()
        if row:
            return {
                "user_id": row["user_id"],
                "username": row["username"],
                "display_name": row["display_name"],
                "role_code": row["role_code"],
                "role_name": row["role_name"],
                "plant_code": row["plant_code"],
                "permissions": sorted(ROLE_PERMISSIONS.get(row["role_code"], set())),
            }
    raise ApiError(401, "UNAUTHORIZED", "缺少有效会话令牌，请先登录或传入 X-Auth-Token")


def require_perm(user: dict, perm: str, message: Optional[str] = None) -> None:
    perms = ROLE_PERMISSIONS.get(user["role_code"], set())
    if perm not in perms:
        raise ApiError(
            403,
            "FORBIDDEN_RBAC",
            message or f"权限拒绝 (403)：当前角色 {user['role_code']}({user['role_name']}) 缺少权限 [{perm}]",
        )


def assert_plant_access(user: dict, target_plant: str) -> None:
    if user["plant_code"] == "ALL" or not target_plant or target_plant == "ALL":
        return
    if user["plant_code"] != target_plant:
        raise ApiError(
            403,
            "FORBIDDEN_PLANT_ISOLATION",
            f"跨基地数据越权拦截 (RULE-024)：当前账号归属 {user['plant_code']}，禁止访问 {target_plant} 基地数据",
        )


def make_esign_hash(operator_id: str, action: str, snapshot: str) -> str:
    digest = hmac.new(_HMAC_SECRET, f"{operator_id}|{action}|{snapshot}".encode("utf-8"), hashlib.sha256).hexdigest()
    return f"sha256:{digest[:16]}...{digest[-6:]}"


def make_sha256(payload_str: str) -> str:
    return "sha256:" + hashlib.sha256(payload_str.encode("utf-8")).hexdigest()
