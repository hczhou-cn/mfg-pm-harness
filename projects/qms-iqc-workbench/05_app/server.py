#!/usr/bin/env python3
"""HTTP REST API and static frontend server for qms-iqc-workbench."""

import argparse
import json
import mimetypes
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from db import get_conn, init_db
from service import (
    ServiceError,
    apply_tightening,
    decide_mrb,
    get_order_by_doc_or_lot,
    get_user,
    list_audit_logs,
    list_mrbs,
    list_orders,
    list_sips,
    list_users,
    publish_sip,
    reverse_order,
    scan_receipt,
    serialize_order,
    sign_mrb,
    stockin_check,
    submit_inspection,
    supplier_dashboard,
    trace_lots,
    urgent_release,
)


def make_handler(db_path: Path, static_dir: Path):
    class IQCHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            # Keep server stdout clean during automated tests; enable with --verbose if desired
            if getattr(self.server, "verbose", False):
                super().log_message(format, *args)

        def send_json(self, code: int, payload: dict):
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(raw)

        def read_json_body(self) -> dict:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            raw = self.rfile.read(length)
            try:
                return json.loads(raw.decode("utf-8"))
            except json.JSONDecodeError:
                raise ServiceError(400, "INVALID_JSON", "请求体不是合法 JSON")

        def current_user(self, conn):
            uid = self.headers.get("X-User-Id", "qm_li").strip()
            return get_user(conn, uid)

        def terminal_id(self) -> str:
            return self.headers.get("X-Terminal-Id", "PC-WEB-01").strip()

        def serve_static(self, rel_path: str):
            clean = "index.html" if rel_path in ("", "/") else rel_path.lstrip("/")
            target = (static_dir / clean).resolve()
            if not str(target).startswith(str(static_dir.resolve())) or not target.is_file():
                self.send_json(404, {"error": "NOT_FOUND", "message": f"资源不存在: {rel_path}"})
                return
            mime, _ = mimetypes.guess_type(str(target))
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_OPTIONS(self):
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-User-Id, X-Terminal-Id, Idempotency-Key")
            self.end_headers()

        def do_GET(self):
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)

            if not path.startswith("/api/"):
                self.serve_static(path)
                return

            conn = get_conn(db_path)
            try:
                if path == "/api/v1/health":
                    self.send_json(200, {"status": "ok", "service": "qms-iqc-workbench"})
                    return
                if path == "/api/v1/users":
                    self.send_json(200, {"users": list_users(conn)})
                    return

                user = self.current_user(conn)

                if path == "/api/v1/iqc/orders":
                    self.send_json(200, {"orders": list_orders(conn, user)})
                elif m := re.match(r"^/api/v1/iqc/orders/([^/]+)$", path):
                    row = get_order_by_doc_or_lot(conn, user, unquote(m.group(1)))
                    self.send_json(200, {"order": serialize_order(row, user)})
                elif path == "/api/v1/sips":
                    self.send_json(200, {"sips": list_sips(conn, user)})
                elif path == "/api/v1/mrbs":
                    self.send_json(200, {"mrbs": list_mrbs(conn, user)})
                elif path == "/api/v1/trace/lots":
                    q = qs.get("q", [""])[0]
                    self.send_json(200, trace_lots(conn, user, q))
                elif path == "/api/v1/audit-logs":
                    self.send_json(200, {"audit_logs": list_audit_logs(conn, user)})
                elif path == "/api/v1/analytics/suppliers/dashboard":
                    self.send_json(200, supplier_dashboard(conn, user))
                else:
                    self.send_json(404, {"error": "NOT_FOUND", "message": f"未知接口: {path}"})
            except ServiceError as e:
                self.send_json(e.status_code, {"error": e.code, "message": e.message, "detail": e.detail})
            finally:
                conn.close()

        def do_POST(self):
            parsed = urlparse(self.path)
            path = parsed.path
            conn = get_conn(db_path)
            try:
                user = self.current_user(conn)
                body = self.read_json_body()
                term = self.terminal_id()

                if path == "/api/v1/iqc/receipts/scan":
                    res = scan_receipt(conn, user, body, term)
                    self.send_json(200, {"order": res})
                elif m := re.match(r"^/api/v1/iqc/lots/([^/]+)/stockin-check$", path):
                    res = stockin_check(conn, user, unquote(m.group(1)), body, term)
                    self.send_json(200, res)
                elif path == "/api/v1/sips/publish":
                    res = publish_sip(conn, user, body, term)
                    self.send_json(200, {"sip": res})
                elif m := re.match(r"^/api/v1/iqc/orders/([^/]+)/submit$", path):
                    idem = self.headers.get("Idempotency-Key")
                    code, res = submit_inspection(conn, user, unquote(m.group(1)), body, idem, term)
                    self.send_json(code, res)
                elif m := re.match(r"^/api/v1/mrb/([^/]+)/sign$", path):
                    res = sign_mrb(conn, user, unquote(m.group(1)), body, term)
                    self.send_json(200, {"mrb": res})
                elif m := re.match(r"^/api/v1/mrb/([^/]+)/decide$", path):
                    res = decide_mrb(conn, user, unquote(m.group(1)), body, term)
                    self.send_json(200, res)
                elif m := re.match(r"^/api/v1/iqc/orders/([^/]+)/urgent-release$", path):
                    res = urgent_release(conn, user, unquote(m.group(1)), body, term)
                    self.send_json(200, {"order": res})
                elif m := re.match(r"^/api/v1/iqc/orders/([^/]+)/reverse$", path):
                    res = reverse_order(conn, user, unquote(m.group(1)), body, term)
                    self.send_json(200, {"order": res})
                elif path == "/api/v1/analytics/tightening/apply":
                    res = apply_tightening(conn, user, body, term)
                    self.send_json(200, res)
                else:
                    self.send_json(404, {"error": "NOT_FOUND", "message": f"未知写接口: {path}"})
            except ServiceError as e:
                self.send_json(e.status_code, {"error": e.code, "message": e.message, "detail": e.detail})
            finally:
                conn.close()

    return IQCHandler


def create_server(host: str, port: int, db_path: Path, verbose: bool = True) -> ThreadingHTTPServer:
    init_db(db_path, seed=True)
    static_dir = APP_DIR / "static"
    srv = ThreadingHTTPServer((host, port), make_handler(db_path, static_dir))
    srv.verbose = verbose
    return srv


def main():
    parser = argparse.ArgumentParser(description="Run qms-iqc-workbench full-stack server.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--db", default=str(APP_DIR / "data" / "iqc.db"))
    args = parser.parse_args()

    srv = create_server(args.host, args.port, Path(args.db), verbose=True)
    print(f"[OK] qms-iqc-workbench running at http://{args.host}:{args.port} (DB: {args.db})")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
        srv.server_close()


if __name__ == "__main__":
    main()
