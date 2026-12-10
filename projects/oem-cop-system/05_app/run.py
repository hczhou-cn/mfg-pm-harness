#!/usr/bin/env python3
"""One-command launcher for the OEM COP Full-Stack Application."""

import argparse
from pathlib import Path
from backend import db, server


def main() -> None:
    parser = argparse.ArgumentParser(description="Start OEM COP Full-Stack System")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8088, help="Bind port (default: 8088)")
    parser.add_argument("--reset-db", action="store_true", help="Reset SQLite DB and reload seed data")
    args = parser.parse_args()

    if args.reset_db:
        db.init_db(force_reset=True)
        print("[OK] SQLite database reset with fresh seed data.")

    server.start_server(host=args.host, port=args.port)


if __name__ == "__main__":
    main()
