"""HTTP integration tests: use temporary dirs, no music or private logs."""
import http.client
import json
from pathlib import Path
import sys
import tempfile
from threading import Thread
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from diagnostic_server import MAX_BYTES, ReportStore, make_server


def sample():
    return {"schema": 1, "version": "0.0.5", "format": "wav",
            "durationSeconds": 30, "log": "generated test log", "droppedLines": 0,
            "startedAt": "2026-01-01T00:00:00Z", "sentAt": "2026-01-01T00:01:00Z",
            "userAgent": "test", "platform": "test", "audioDiagnostics": True,
            "finalContext": {"state": "running"}, "finalState": {"completed": 6}}


class DiagnosticServerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.web = root / "repo" / "practice"
        self.web.mkdir(parents=True)
        (self.web / "blocks.html").write_text("test page", encoding="utf-8")
        self.logs = root / "private"
        self.store = ReportStore(self.logs, self.web, max_reports=2)
        self.server = make_server(("127.0.0.1", 0), self.store, self.web)
        self.thread = Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.close)
        self.origin = f"http://127.0.0.1:{self.server.server_port}"

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def request(self, method="POST", path="/api/diagnostics", body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            if body is None and method == "POST":
                body = json.dumps(sample())
            h = {"Origin": self.origin, "Content-Type": "application/json"}
            h.update(headers or {})
            conn.request(method, path, body=body, headers=h)
            response = conn.getresponse()
            return response.status, response.read()
        finally:
            conn.close()

    def test_success_unique_private_receipts_static_unchanged_and_quota(self):
        self.assertEqual(self.request("GET", "/blocks.html"), (200, b"test page"))
        ids = []
        for _ in range(2):
            status, payload = self.request()
            self.assertEqual(status, 201)
            report_id = json.loads(payload)["id"]
            self.assertRegex(report_id, r"^[a-f0-9]{32}$")
            ids.append(report_id)
            self.assertEqual(json.loads((self.logs / (report_id + ".json")).read_text())["report"], sample())
            self.assertEqual(self.request("GET", "/" + report_id + ".json")[0], 404)
        self.assertNotEqual(*ids)
        self.assertEqual(self.request()[0], 507)
        self.assertEqual(len(list(self.logs.iterdir())), 2)

    def test_http_requires_matching_origin_even_with_proxy_hints(self):
        secure = self.origin.replace("http:", "https:")
        for headers in ({}, {"Origin": "null"}, {"Origin": self.origin + "/"},
                        {"Origin": self.origin, "Host": ""},
                        {"Origin": secure},
                        {"Origin": secure, "X-Forwarded-Proto": "https"},
                        {"Origin": secure, "Forwarded": "proto=https"}):
            with self.subTest(headers=headers):
                conn = http.client.HTTPConnection(*self.server.server_address, timeout=5)
                try:
                    conn.request("POST", "/api/diagnostics", body=b"", headers=headers)
                    self.assertEqual(conn.getresponse().status, 403)
                finally:
                    conn.close()
        self.assertEqual(list(self.logs.iterdir()), [])

    def test_reject_bad_origin_type_schema_path_and_size_without_files(self):
        for kwargs, expected in [
            ({"headers":{"Origin":"http://foreign.example"}},403),
            ({"headers":{"Origin":""}},403),
            ({"headers":{"Content-Type":"text/plain"}},415),
            ({"body":"{"},400),
            ({"body":json.dumps({**sample(),"log":""})},400),
            ({"body":json.dumps({**sample(),"schema":True})},400),
            ({"path":"/api/diagnostics/../x"},404),
            ({"body":"", "headers":{"Content-Length":str(MAX_BYTES+1)}},413)
        ]:
            with self.subTest(kwargs=kwargs):
                self.assertEqual(self.request(**kwargs)[0],expected)
        self.assertEqual(list(self.logs.iterdir()), [])

    def test_arbitrary_grid_duration(self):
        self.assertEqual(self.request(body=json.dumps({**sample(), "durationSeconds": 185}))[0], 201)
        for duration in (5, 13, 605, 15.0, True, "15"):
            with self.subTest(duration=duration):
                self.assertEqual(self.request(body=json.dumps({**sample(), "durationSeconds": duration}))[0], 400)

    def test_automatic_report_receipt_is_idempotent_and_ip_server_observed(self):
        report = {**sample(), "reportId": "a"*32, "clientId":"b"*32,
                  "runId":"c"*32, "reportKind":"final"}
        body = json.dumps(report)
        first = self.request(body=body)
        self.assertEqual(first[0], 201)
        self.assertEqual(self.request(body=body), first)
        self.assertEqual(len(list(self.logs.iterdir())), 1)
        saved = json.loads((self.logs / ("a"*32+".json")).read_text())
        self.assertEqual(saved["remoteAddress"], "127.0.0.1")
        self.assertEqual(saved["report"], report)
        self.assertEqual(self.request(body=json.dumps({**report,"log":"different"}))[0],400)
        self.assertEqual(self.request(body=json.dumps({**report,"reportId":"../bad"}))[0],400)
        self.assertEqual(self.request(body=json.dumps({**report,"clientId":"bad"}))[0],400)

    def test_connectivity_receipts_get_head_private_and_validated(self):
        query = "/connectivity.txt?run=" + "a"*32 + "&probe="
        self.assertEqual(self.request("HEAD", query + "1"), (200, b""))
        self.assertEqual(self.request("GET", query + "2"), (200, b"ok\n"))
        self.assertEqual(self.request("GET", query + "0")[0], 400)
        self.assertEqual(self.request("GET", "/probe-receipts.jsonl")[0], 404)
        rows = [json.loads(line) for line in (self.logs / "probe-receipts.jsonl").read_text().splitlines()]
        self.assertEqual([(r["seq"], r["method"]) for r in rows], [(1,"HEAD"),(2,"GET")])
        self.assertTrue(all(r["runId"] == "a"*32 for r in rows))
        self.assertEqual(list(self.logs.glob("*.json")), [])

    def test_logs_must_be_outside_repo(self):
        with self.assertRaisesRegex(ValueError, "outside the repository"):
            ReportStore(self.web / "logs", self.web)
        with self.assertRaises(ValueError):
            ReportStore(self.web.parent / "logs", self.web)


if __name__ == "__main__":
    unittest.main()

