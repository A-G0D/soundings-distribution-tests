import json
import tempfile
import unittest
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread

from app import server
from reports import build, encode, replay, table

SPEC = {"dataset": "raisin", "case": "local", "n": 64, "seed": 42}
CSV = "Field,Score\r\n" + "\r\n".join(f"{i},{i**2}" for i in range(32))


class Reports(unittest.TestCase):
    def test_csv_reject(self):
        for x in [
            "",
            CSV[:20],
            CSV.replace("Field", "SCORE"),
            CSV.replace("Field", "<script>"),
            CSV + "\n1,NaN",
            CSV + "\n1,",
            CSV + "\n1,2,3",
            CSV + "\n1,inf",
            CSV + '\n"unclosed,2',
            CSV + "\n0,1" * 300,
            {},
            None,
        ]:
            with self.subTest(x=str(x)[:50]), self.assertRaises(ValueError):
                table(x)
        with self.assertRaises(ValueError):
            build(
                {"reference": CSV, "incoming": CSV.replace("Field", "Other"), "seed": 1}
            )

    def test_replay(self):
        r = build(SPEC)
        replay(r)
        r["alarm"] = not r["alarm"]
        with self.assertRaises(ValueError):
            replay(r)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.csv"
            path.write_bytes(CSV.encode())
            r = build({"reference": CSV, "incoming": CSV, "seed": 1})
            replay(r, path, path)
            self.assertNotIn(CSV, json.dumps(r))

    def test_http(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            server(0, Path(tmp) / "test.sqlite") as s,
        ):
            Thread(target=s.serve_forever, daemon=True).start()
            self.addCleanup(s.shutdown)

            def request(route, payload=None, **headers):
                conn = HTTPConnection("127.0.0.1", s.server_port, timeout=5)
                conn.request(
                    "GET" if payload is None else "POST",
                    route,
                    payload,
                    {"Content-Type": "application/json", **headers},
                )
                response = conn.getresponse()
                body = response.read()
                conn.close()
                return response.status, json.loads(body)

            for data in [
                b"{",
                b"\xff",
                b'{"a":1,"a":2}',
                b"[]",
                b"[" * 2000,
                encode({**SPEC, "n": 500}),
                encode({**SPEC, "dataset": []}),
                encode({**SPEC, "seed": True}),
                encode({**SPEC, "extra": 1}),
            ]:
                self.assertEqual(request("/api/review", data)[0], 400)
            self.assertEqual(request("/api/review", b" " * 512001)[0], 413)
            self.assertEqual(
                request("/api/review", b"{}", Origin="https://example.com")[0], 403
            )
            self.assertEqual(
                request("/api/review", b"{}", **{"Content-Type": "text/plain"})[0], 415
            )
            self.assertEqual(request("/../app.py")[0], 404)
            self.assertEqual(request("/api/reports")[1], [])
            body = encode(SPEC)
            r = request("/api/review", body)[1]
            self.assertEqual(request("/api/reports")[1], [])
            key = request("/api/reports", body)[1]["id"]
            self.assertEqual(request("/api/reports", body)[1]["id"], key)
            self.assertEqual(len(request("/api/reports")[1]), 1)
            self.assertEqual(request("/api/reports/" + key)[1], r)
