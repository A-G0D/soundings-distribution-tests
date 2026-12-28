"""Local, single-user review server and offline report replay."""

import argparse
import hashlib
import json
import re
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import BoundedSemaphore

from reports import build, encode, replay

ROOT = Path(__file__).parent
ASSETS = {
    "/": ("web/index.html", "text/html"),
    "/style.css": ("web/style.css", "text/css"),
    "/app.js": ("web/app.js", "text/javascript"),
    "/api/evaluation": ("evaluation.json", "application/json"),
}
LIMIT = 512000
AVAILABLE = BoundedSemaphore(2)


def connect(path):
    db = sqlite3.connect(path)
    db.execute(
        "CREATE TABLE IF NOT EXISTS reports(id TEXT PRIMARY KEY,title TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP,payload BLOB)"
    )
    return db


def save(path, report):
    body = encode(report)
    key = hashlib.sha256(body).hexdigest()
    with closing(connect(path)) as db, db:
        db.execute(
            "INSERT OR IGNORE INTO reports(id,title,payload) VALUES(?,?,?)",
            (key, report["title"], body),
        )
    return key


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON key.")
    return obj


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def respond(self, code, body, mime="application/json"):
        if not isinstance(body, bytes):
            body = encode(body)
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self' 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        port = self.server.server_port
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        return self.headers.get("Host") in hosts and self.headers.get("Origin") in {
            None,
            *("http://" + s for s in hosts),
        }

    def do_GET(self):
        if not self.allowed():
            return self.respond(403, {"error": "Local access only."})
        if self.path in ASSETS:
            path, mime = ASSETS[self.path]
            return self.respond(200, (ROOT / path).read_bytes(), mime)
        if self.path == "/api/reports":
            with closing(connect(self.server.db)) as db:
                rows = db.execute(
                    "SELECT id,title,created FROM reports ORDER BY rowid DESC"
                )
                return self.respond(
                    200, [{"id": i, "title": t, "created": c} for i, t, c in rows]
                )
        if re.fullmatch("/api/reports/[0-9a-f]{64}", self.path):
            with closing(connect(self.server.db)) as db:
                row = db.execute(
                    "SELECT payload FROM reports WHERE id=?",
                    (self.path.split("/")[-1],),
                ).fetchone()
                if row:
                    return self.respond(200, row[0])
        self.respond(404, {"error": "Not found."})

    def do_POST(self):
        if not self.allowed():
            return self.respond(403, {"error": "Local access only."})
        if self.path not in ("/api/review", "/api/reports"):
            return self.respond(404, {"error": "Not found."})
        if self.headers.get_content_type() != "application/json":
            return self.respond(415, {"error": "Send JSON."})
        length = self.headers.get("Content-Length", "")
        if (
            not re.fullmatch("[0-9]{1,7}", length)
            or int(length) > LIMIT
            or self.headers.get("Transfer-Encoding")
        ):
            return self.respond(413, {"error": "Supply at most 512,000 bytes."})
        try:
            spec = json.loads(
                self.rfile.read(int(length)).decode(), object_pairs_hook=unique
            )
            with AVAILABLE:
                result = build(spec)
        except (RecursionError, UnicodeError, json.JSONDecodeError):
            return self.respond(400, {"error": "Invalid UTF-8 JSON."})
        except ValueError as e:
            return self.respond(400, {"error": str(e)})
        if self.path == "/api/reports":
            return self.respond(200, {"id": save(self.server.db, result)})
        self.respond(200, result)


def server(port, db):
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    httpd.db = db
    return httpd


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--db", type=Path, default=ROOT / "reviews.sqlite")
    parser.add_argument("--verify", type=Path)
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--incoming", type=Path)
    args = parser.parse_args()
    if args.verify:
        replay(
            json.loads(args.verify.read_bytes(), object_pairs_hook=unique),
            args.reference,
            args.incoming,
        )
        print("Report reproduced")
    else:
        with server(args.port, args.db) as httpd:
            print(f"Soundings at http://127.0.0.1:{httpd.server_port}", flush=True)
            httpd.serve_forever()
