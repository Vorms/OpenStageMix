"""Local Practice static server with private diagnostic report uploads.

No authentication or TLS: use only a trusted private LAN, never expose publicly.
Run from any directory with Python 3.12; no third-party packages.
"""
import argparse
from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import tempfile
from threading import Lock
from uuid import uuid4

MAX_BYTES = 1024 * 1024
MAX_REPORTS = 100
MAX_PROBE_BYTES = 1024 * 1024
PROBE = re.compile(r"/connectivity\.txt\?run=([a-f0-9]{32})&probe=([1-9][0-9]{0,8})")
PRACTICE_ROOT = Path(__file__).resolve().parents[1]


def validate_report(body):
    """Decode strictly bounded JSON and validate required client fields."""
    def reject_constant(value):
        raise ValueError("Non-finite JSON number")
    report = json.loads(body.decode("utf-8"), parse_constant=reject_constant)
    if not isinstance(report, dict) or type(report.get("schema")) is not int or report["schema"] != 1:
        raise ValueError("Invalid report schema")
    if not isinstance(report.get("version"), str) or not re.fullmatch(r"\d{1,6}\.\d{1,6}\.\d{1,6}", report["version"]):
        raise ValueError("Invalid version")
    duration = report.get("durationSeconds")
    if (report.get("format") not in ("wav", "m4a") or type(duration) is not int
            or not 10 <= duration <= 600 or duration % 5):
        raise ValueError("Invalid format or duration")
    if not isinstance(report.get("log"), str) or not report["log"].strip():
        raise ValueError("Missing log")
    if type(report.get("droppedLines")) is not int or report["droppedLines"] < 0:
        raise ValueError("Invalid dropped line count")
    for field in ("startedAt", "sentAt", "userAgent", "platform"):
        if not isinstance(report.get(field), str) or len(report[field]) > 2048:
            raise ValueError(f"Invalid {field}")
    if type(report.get("audioDiagnostics")) is not bool:
        raise ValueError("Invalid audio diagnostics flag")
    for field in ("finalContext", "finalState"):
        if field not in report or (report[field] is not None and not isinstance(report[field], dict)):
            raise ValueError(f"Invalid {field}")
    for field in ("clientId", "runId", "reportId"):
        if field in report and (not isinstance(report[field], str) or
                                not re.fullmatch(r"[0-9a-f]{32}", report[field])):
            raise ValueError(f"Invalid {field}")
    if "reportKind" in report and report["reportKind"] not in ("start", "checkpoint", "final"):
        raise ValueError("Invalid report kind")
    return report


class ReportStore:
    """Write uniquely named reports atomically; keep them outside the repository."""

    def __init__(self, directory, web_root=PRACTICE_ROOT, max_reports=MAX_REPORTS):
        self.directory = Path(directory).expanduser().resolve()
        root = Path(web_root).resolve()
        # The default web root is practice/, whose parent is the public repo.
        if self.directory.is_relative_to(root.parent):
            raise ValueError("Report directory must be outside the repository")
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.max_reports = max_reports
        self.lock = Lock()

    def record_probe(self, run_id, seq, method):
        """Bounded private receipt; means request reached this handler, not that the client got the response."""
        row = {"receivedAt": datetime.now(timezone.utc).isoformat(),
               "runId": run_id, "seq": seq, "method": method}
        payload = (json.dumps(row, separators=(",", ":")) + "\n").encode("utf-8")
        with self.lock:
            path = self.directory / "probe-receipts.jsonl"
            if path.exists() and path.stat().st_size + len(payload) > MAX_PROBE_BYTES:
                path.replace(self.directory / "probe-receipts.previous.jsonl")
            with path.open("ab") as stream:
                stream.write(payload)

    def save(self, report, remote_address=None):
        """Return server-generated ID only after the file is committed."""
        with self.lock:
            report_id = report.get("reportId") or uuid4().hex
            if not re.fullmatch(r"[0-9a-f]{32}", report_id):
                raise ValueError("Invalid report ID")
            target = self.directory / f"{report_id}.json"
            if target.exists() and report.get("reportId"):
                existing = json.loads(target.read_text(encoding="utf-8"))
                if existing.get("report") != report:
                    raise ValueError("Conflicting report ID")
                return report_id
            if sum(1 for _ in self.directory.glob("*.json")) >= self.max_reports:
                raise OverflowError("Report quota reached")
            envelope = {"receivedAt": datetime.now(timezone.utc).isoformat(),
                        "report": report, "remoteAddress": remote_address}
            temp = None
            try:
                with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8",
                                                 dir=self.directory, delete=False) as stream:
                    temp = Path(stream.name)
                    json.dump(envelope, stream, ensure_ascii=True, allow_nan=False)
                    stream.write("\n")
                temp.rename(target)
            finally:
                if temp is not None:
                    temp.unlink(missing_ok=True)
            return report_id


class DiagnosticHandler(SimpleHTTPRequestHandler):
    """Same-origin JSON-only POST plus existing static file behavior."""

    def __init__(self, *args, store, directory, **kwargs):
        self.store = store
        super().__init__(*args, directory=str(directory), **kwargs)

    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def reply(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def serve_probe(self):
        if not self.path.startswith("/connectivity.txt?"):
            return False
        match = PROBE.fullmatch(self.path)
        if not match:
            self.send_error(400, "Invalid connectivity probe")
            return True
        try:
            self.store.record_probe(match[1], int(match[2]), self.command)
        except OSError:
            # The probe still measures reachability if diagnostic storage fails.
            self.log_error("Could not save connectivity receipt")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", "3")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command == "GET":
            self.wfile.write(b"ok\n")
        return True

    def do_GET(self):
        if not self.serve_probe():
            super().do_GET()

    def do_HEAD(self):
        if not self.serve_probe():
            super().do_HEAD()

    def expected_origin(self, host):
        return "http://" + host

    def do_POST(self):
        if self.path != "/api/diagnostics":
            self.reply(404, {"error": "Unknown endpoint"})
            return
        host = self.headers.get("Host")
        if not host or self.headers.get("Origin") != self.expected_origin(host):
            self.reply(403, {"error": "Same-origin upload required"})
            return
        if self.headers.get_content_type() != "application/json":
            self.reply(415, {"error": "Expected application/json"})
            return
        lengths = self.headers.get_all("Content-Length") or []
        if self.headers.get("Transfer-Encoding") or len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,10}", lengths[0]):
            self.reply(411, {"error": "Valid Content-Length required"})
            return
        size = int(lengths[0])
        if not 0 < size <= MAX_BYTES:
            self.reply(413, {"error": "Report exceeds size limit"})
            return
        try:
            body = self.rfile.read(size)
            if len(body) != size:
                raise ValueError("Incomplete body")
            report = validate_report(body)
            report_id = self.store.save(report, self.client_address[0])
        except (ValueError, RecursionError):
            self.reply(400, {"error": "Invalid diagnostic report"})
            return
        except OverflowError:
            self.reply(507, {"error": "Report quota reached; archive old reports locally"})
            return
        except OSError:
            self.reply(500, {"error": "Could not save report"})
            return
        self.reply(201, {"id": report_id})


def make_server(address, store, web_root=PRACTICE_ROOT):
    """Construct a standard threaded HTTP server serving the Practice tree."""
    return ThreadingHTTPServer(address, partial(DiagnosticHandler, store=store, directory=web_root))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bind", default="127.0.0.1",
                        help="Use 0.0.0.0 only on a trusted private LAN")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--log-dir", type=Path, default=Path.home() / "OpenStageMix-Practice-logs")
    args = parser.parse_args()
    try:
        store = ReportStore(args.log_dir)
        with make_server((args.bind, args.port), store) as server:
            print(f"Practice server: http://{args.bind}:{server.server_port}/", flush=True)
            print(f"Private diagnostic reports: {store.directory}", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError) as error:
        parser.exit(1, f"Server failed: {error}\n")


if __name__ == "__main__":
    main()

