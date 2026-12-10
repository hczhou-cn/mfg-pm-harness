"""HTTP REST API Router & Static Frontend Server for OEM COP System (Zero external dependencies)."""

import json
import mimetypes
import re
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional, Tuple

from . import auth, db, services

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


class CopAppServer(ThreadingHTTPServer):
    allow_reuse_address = True

    def __init__(self, server_address: Tuple[str, int], db_path: Optional[Path] = None):
        self.db_path = db.init_db(db_path)
        self.db_lock = threading.Lock()
        super().__init__(server_address, CopRequestHandler)


class CopRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args) -> None:
        # Quiet logging during tests unless verbose
        if getattr(self.server, "verbose", False):
            super().log_message(format, *args)

    def _send_json(self, status_code: int, payload: dict) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        if not raw.strip():
            return {}
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            raise auth.ApiError(400, "INVALID_JSON", "请求体不是合法 JSON")

    def _serve_static(self, path: str) -> None:
        rel = "index.html" if path in ("/", "", "/index.html") else path.lstrip("/")
        file_path = (FRONTEND_DIR / rel).resolve()
        if not str(file_path).startswith(str(FRONTEND_DIR.resolve())) or not file_path.is_file():
            self._send_json(404, {"error": "NOT_FOUND", "message": f"Static asset not found: {path}"})
            return
        mime, _ = mimetypes.guess_type(str(file_path))
        content = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def _dispatch(self, method: str) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if not path.startswith("/api/"):
            if method == "GET":
                self._serve_static(path)
                return
            self._send_json(405, {"error": "METHOD_NOT_ALLOWED"})
            return

        if path == "/api/v1/health" and method == "GET":
            self._send_json(200, {"status": "ok", "service": "oem-cop-system"})
            return

        with self.server.db_lock:
            conn = db.get_connection(self.server.db_path)
            try:
                # Auth endpoints (no token required)
                if path == "/api/v1/auth/login" and method == "POST":
                    body = self._read_json()
                    res = auth.login_user(conn, body.get("username", ""), body.get("password", ""))
                    self._send_json(200, res)
                    return

                if path == "/api/v1/auth/users" and method == "GET":
                    rows = conn.execute(
                        "SELECT user_id, username, display_name, role_code, role_name, plant_code FROM users ORDER BY role_code ASC"
                    ).fetchall()
                    self._send_json(200, {"users": [dict(r) for r in rows]})
                    return

                # Authenticate all business APIs
                token = self.headers.get("X-Auth-Token")
                quick_role = self.headers.get("X-Demo-User")
                user = auth.resolve_user(conn, token, quick_role)

                # -------- Dashboard & Vehicles --------
                if path == "/api/v1/dashboard" and method == "GET":
                    plant_filter = (qs.get("plant") or [None])[0]
                    self._send_json(200, services.get_dashboard(conn, user, plant_filter))
                    return

                if path == "/api/v1/vehicles" and method == "GET":
                    plant_filter = (qs.get("plant") or [None])[0]
                    self._send_json(200, {"vehicles": services.list_vehicles_with_details(conn, user, plant_filter)})
                    return

                # -------- FR-001: Baselines (API-101) --------
                if path == "/api/v1/baselines/models" and method == "GET":
                    self._send_json(200, {"baselines": services.list_baselines(conn, user)})
                    return
                if path == "/api/v1/baselines/models" and method == "POST":
                    self._send_json(200, services.create_baseline(conn, user, self._read_json()))
                    return
                m = re.match(r"^/api/v1/baselines/models/([^/]+)/reverse$", path)
                if m and method == "POST":
                    self._send_json(200, services.modify_or_reverse_baseline(conn, user, m.group(1)))
                    return

                # -------- FR-002: 3C Certificates & Whitelists (API-102) --------
                if path == "/api/v1/ccc-certificates" and method == "GET":
                    self._send_json(200, services.list_ccc_and_whitelist(conn))
                    return
                if path == "/api/v1/ccc-certificates/scan-expiry" and method == "POST":
                    self._send_json(200, services.scan_ccc_expiry(conn, user))
                    return
                m = re.match(r"^/api/v1/ccc-certificates/([^/]+)/status$", path)
                if m and method in ("PATCH", "POST"):
                    self._send_json(200, services.update_ccc_cert_status(conn, user, m.group(1), self._read_json()))
                    return

                # -------- FR-003 & FR-004: ECN Reviews (API-103 / API-104) --------
                if path == "/api/v1/ecn-reviews" and method == "GET":
                    self._send_json(200, {"ecn_reviews": services.list_ecn_reviews(conn)})
                    return
                if path == "/api/v1/ecn-reviews/inbound" and method == "POST":
                    code, payload = services.inbound_ecn(conn, user, self._read_json())
                    self._send_json(code, payload)
                    return
                m = re.match(r"^/api/v1/ecn-reviews/([^/]+)/assess$", path)
                if m and method == "POST":
                    self._send_json(200, services.assess_ecn(conn, user, m.group(1), self._read_json()))
                    return
                m = re.match(r"^/api/v1/ecn-reviews/([^/]+)/filing$", path)
                if m and method == "POST":
                    self._send_json(200, services.upload_ecn_filing(conn, user, m.group(1), self._read_json()))
                    return
                m = re.match(r"^/api/v1/ecn-reviews/([^/]+)/release-breakpoint$", path)
                if m and method == "POST":
                    self._send_json(200, services.release_ecn_breakpoint(conn, user, m.group(1), self._read_json()))
                    return
                m = re.match(r"^/api/v1/ecn-reviews/([^/]+)/rollback$", path)
                if m and method == "POST":
                    self._send_json(200, services.rollback_ecn_breakpoint(conn, user, m.group(1)))
                    return

                # -------- FR-005, FR-006, FR-007: Workshop Verify & Line-off (API-105~107) --------
                if path == "/api/v1/workshop/part-verify" and method == "POST":
                    code, payload = services.verify_workshop_part(conn, user, self._read_json())
                    self._send_json(code, payload)
                    return
                if path == "/api/v1/workshop/ecu-verify" and method == "POST":
                    self._send_json(200, services.verify_workshop_ecu(conn, user, self._read_json()))
                    return
                if path == "/api/v1/workshop/controlled-lineoff" and method == "POST":
                    self._send_json(200, services.authorize_controlled_lineoff(conn, user, self._read_json()))
                    return

                # -------- FR-008 & FR-009: EOL Inspection & Unlock (API-108 / API-109) --------
                if path == "/api/v1/eol/inspections/submit" and method == "POST":
                    self._send_json(200, services.submit_eol_inspection(conn, user, self._read_json()))
                    return
                m = re.match(r"^/api/v1/eol/holds/([^/]+)/unlock$", path)
                if m and method == "POST":
                    self._send_json(200, services.unlock_hold(conn, user, m.group(1), self._read_json()))
                    return

                # -------- FR-010 & FR-011: Cert Gate, Print, Special Release, Void (API-110~112) --------
                if path == "/api/v1/cert-gate/verify" and method == "POST":
                    self._send_json(200, services.verify_cert_gate(conn, user, self._read_json()))
                    return
                if path == "/api/v1/cert-gate/confirm-print" and method == "POST":
                    self._send_json(200, services.confirm_cert_print(conn, user, self._read_json()))
                    return
                if path == "/api/v1/cert-gate/special-release" and method == "POST":
                    self._send_json(200, services.special_release_cert(conn, user, self._read_json()))
                    return
                if path == "/api/v1/cert-gate/void-reprint" and method == "POST":
                    self._send_json(200, services.void_and_reprint_cert(conn, user, self._read_json()))
                    return

                # -------- FR-012 & FR-013: COP Periodic Tests (API-113 / API-114) --------
                if path == "/api/v1/cop-tests" and method == "GET":
                    self._send_json(200, {"cop_tests": services.list_cop_tests(conn, user)})
                    return
                if path == "/api/v1/cop-tests/plans/generate" and method == "POST":
                    self._send_json(200, services.generate_cop_plan(conn, user, self._read_json()))
                    return
                m = re.match(r"^/api/v1/cop-tests/tasks/([^/]+)/results$", path)
                if m and method == "POST":
                    self._send_json(200, services.submit_cop_test_result(conn, user, m.group(1), self._read_json()))
                    return

                # -------- FR-014 & FR-015: Containment & 8D (API-115) --------
                if path == "/api/v1/containment" and method == "GET":
                    self._send_json(200, {"containments": services.list_containments(conn)})
                    return
                if path == "/api/v1/containment/trace-and-hold" and method == "POST":
                    self._send_json(200, services.reverse_trace_and_hold(conn, user, self._read_json()))
                    return
                m = re.match(r"^/api/v1/containment/([^/]+)/8d$", path)
                if m and method == "POST":
                    self._send_json(200, services.update_or_close_8d(conn, user, m.group(1), self._read_json()))
                    return

                # -------- FR-016: VIN Dossier & Audit Logs (API-116) --------
                m = re.match(r"^/api/v1/audit/vin-dossier/([^/]+)/export$", path)
                if m and method == "GET":
                    self._send_json(200, services.export_vin_dossier(conn, user, m.group(1)))
                    return
                if path == "/api/v1/audit/logs" and method == "GET":
                    self._send_json(200, services.list_audit_and_integrations(conn, user))
                    return

                self._send_json(404, {"error": "ENDPOINT_NOT_FOUND", "message": f"{method} {path}"})
            except auth.ApiError as exc:
                self._send_json(exc.status_code, {"error": exc.code, "message": exc.message, "detail": exc.detail})
            except Exception as exc:
                self._send_json(500, {"error": "INTERNAL_ERROR", "message": str(exc)})
            finally:
                conn.close()

    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_POST(self) -> None:
        self._dispatch("POST")

    def do_PATCH(self) -> None:
        self._dispatch("PATCH")


def start_server(host: str = "127.0.0.1", port: int = 8088, db_path: Optional[Path] = None, verbose: bool = True) -> None:
    srv = CopAppServer((host, port), db_path=db_path)
    srv.verbose = verbose
    print(f"[OK] OEM COP Full-Stack Server running at http://{host}:{port}")
    print(f"     SQLite DB: {srv.db_path}")
    print("     Press Ctrl+C to stop.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n[INFO] Shutting down server...")
    finally:
        srv.server_close()
