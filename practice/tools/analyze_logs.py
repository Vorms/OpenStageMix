"""Summarize private Practice diagnostic JSON without printing raw logs or identities.

Python 3.12, standard library only. Read-only; latest distinct runs by default.
All timing fields use milliseconds unless explicitly named otherwise.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
import statistics
import sys

MAX_FILE_BYTES = 8 * 1024 * 1024
MAX_FILES = 500
NUMBER = r"(\d{1,10}(?:\.\d{1,6})?)"
SIGNED = r"(-?\d{1,10}(?:\.\d{1,6})?)"
ID = re.compile(r"[0-9a-f]{32}")
VERSION = re.compile(r"\d{1,6}\.\d{1,6}\.\d{1,6}")
PREFIX = re.compile(r"^\[\d\d:\d\d:\d\d\.\d{3} UTC\] ")
TRACK = re.compile(rf"^\[load\] Block (\d+) track (\d+)/(\d+): headers={NUMBER} ms; body={NUMBER} ms; fetch={NUMBER} ms; decode={NUMBER} ms; total={NUMBER} ms; bytes=(\d+);")
SUMMARY = re.compile(rf"^\[load\] Block (\d+) summary: (\d+)/(\d+) tracks; bytes=(\d+); fetch={NUMBER} ms; decode={NUMBER} ms; total={NUMBER} ms;")
PARALLEL_SUMMARY = re.compile(rf"; http_wall={NUMBER} ms; parallel=(1|2|4|8); peak_encoded_bytes=(\d+)\.$")
ENGINE = re.compile(rf"^Block (\d+)/(\d+) loaded in {NUMBER} s; reserved {NUMBER} MiB PCM\.")
SCHEDULE = re.compile(rf"^Block (\d+) scheduled at {NUMBER} s; lead {SIGNED} s; (\d+) sources\.")
PCM = re.compile(rf"^\[audio\] Block (\d+) decoded PCM: .*; scan={NUMBER} ms\.$")
ABORT = re.compile(rf"^\[load\] Block (\d+) (aborted|failed): (?:track (\d+)/(\d+) phase=([a-z-]+) for {NUMBER} ms|between tracks); completed=(\d+)/(\d+); elapsed={NUMBER} ms\.")
UNDERRUN = re.compile(rf"^Underrun: (?:next )?block (\d+) .*?Lead={SIGNED} ms[.;]")
STARTUP = re.compile(rf"^Startup (WAV|M4A): first block prepared in {NUMBER} ms\.$")
SELECT = re.compile(r"^Automatic format: (WAV|M4A); initial PCM target=(\d+) blocks\.$")
PREBUFFER = re.compile(r"^Prebuffer target: (\d+) blocks\.$")
END = re.compile(r"^Block (\d+) ended; (\d+)/(\d+) complete\.$")
HTTP = re.compile(r"\bHTTP ([1-5]\d\d)\b")


def finite(value):
    """Return a finite number or None; booleans are not measurements."""
    if isinstance(value, (float, int)) and not isinstance(value, bool):
        try:
            if math.isfinite(value):
                return value
        except OverflowError:
            pass
    return None


def integer(value, low, high):
    return value if type(value) is int and low <= value <= high else None


def distribution(values):
    """Nearest-rank percentiles; report the sample count, not estimated tails."""
    numbers = sorted(v for v in values if finite(v) is not None)
    if not numbers:
        return {"n": 0}
    def percentile(p):
        return round(numbers[max(0, math.ceil(p * len(numbers)) - 1)], 1)
    return {"n": len(numbers), "mean": round(statistics.fmean(numbers), 1),
            "min": round(numbers[0], 1), "max": round(numbers[-1], 1),
            "p50": percentile(.5), "p95": percentile(.95), "p99": percentile(.99)}


def timestamp(value, fallback):
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is not None:
            return parsed.astimezone(timezone.utc)
    except (ValueError, TypeError, OverflowError):
        pass
    return fallback


def read_probe_receipts(directory):
    """Read the bounded local receipt journals; never output their identifiers."""
    keys = set()
    available = False
    for filename in ("probe-receipts.previous.jsonl", "probe-receipts.jsonl"):
        path = directory / filename
        if path.is_symlink():
            continue
        try:
            with path.open("rb") as stream:
                raw = stream.read(1024 * 1024 + 1)
            if len(raw) > 1024 * 1024:
                continue
            available = True
            for line in raw.splitlines():
                try:
                    row = json.loads(line)
                    if not isinstance(row, dict):
                        continue
                    run, seq, method = row.get("runId"), row.get("seq"), row.get("method")
                    if isinstance(run, str) and ID.fullmatch(run) and integer(seq, 1, 999999999) and method in ("HEAD", "GET"):
                        keys.add((run, seq, method))
                except (ValueError, RecursionError):
                    continue
        except OSError:
            continue
    return keys if available else None


def score_summary(data):
    """Only allowlisted score interactions, no URLs or filenames."""
    raw = data.get("scoreActivity")
    if not isinstance(raw, dict):
        return None
    actions = ("open", "close", "page", "automaticPage", "zoom", "retry", "loaded", "error", "follow", "seek")
    counts = raw.get("counts")
    counts = {a: integer(counts.get(a), 0, 10**9) for a in actions} if isinstance(counts, dict) else {}
    events = []
    if isinstance(raw.get("events"), list):
        for item in raw["events"][-64:]:
            if not isinstance(item, dict) or item.get("action") not in actions:
                continue
            page, zoom, seconds = item.get("page"), item.get("zoom"), finite(item.get("seconds"))
            if integer(page, 1, 2) is not None and integer(zoom,50,200) in (50,75,90,100,125,150,200) and seconds is not None and 0 <= seconds <= 600:
                events.append({"action":item["action"], "page":page, "zoom":zoom, "seconds":seconds})
    return {"demo": data.get("scoreDemo") is True, "counts":counts,
            "events":events, "dropped":integer(raw.get("dropped"),0,10**9)}


def connectivity_summary(data, receipts=None):
    trace = data.get("connectivity")
    if not isinstance(trace, dict):
        return None
    probes = trace.get("probes")
    events = trace.get("events")
    run = data.get("runId")
    methods, outcomes, statuses, browser_events = Counter(), Counter(), Counter(), Counter()
    timings = {"HEAD": [], "GET": []}
    received = received_failed = not_observed = 0
    details = []
    event_details = []
    for row in probes[-256:] if isinstance(probes, list) else []:
        if not isinstance(row, dict):
            continue
        seq, method, outcome = row.get("seq"), row.get("method"), row.get("outcome")
        if not integer(seq, 1, 999999999) or method not in ("HEAD", "GET") or outcome not in (
                "ok", "http-error", "invalid-body", "network-error", "timeout", "cancelled"):
            continue
        ms = finite(row.get("durationMs"))
        status = integer(row.get("status"), 100, 599)
        methods[method] += 1
        outcomes[method + ":" + outcome] += 1
        if ms is not None and 0 <= ms <= 10**7:
            timings[method].append(ms)
        else:
            ms = None
        if status:
            statuses[status] += 1
        seen = None
        if receipts is not None and isinstance(run, str) and ID.fullmatch(run):
            seen = (run, seq, method) in receipts
            received += int(seen)
            received_failed += int(seen and outcome != "ok")
            not_observed += int(not seen)
        utc = timestamp(row.get("utc"), None)
        details.append({"seq": seq, "method": method, "outcome": outcome, "status": status,
                        "ms": ms, "utc": utc.isoformat() if utc else None, "server_receipt": seen})
    for row in events[-128:] if isinstance(events, list) else []:
        if isinstance(row, dict) and row.get("kind") in ("initial", "online", "offline"):
            browser_events[row["kind"]] += 1
            utc = timestamp(row.get("utc"), None)
            event_details.append({"kind": row["kind"], "utc": utc.isoformat() if utc else None,
                                  "online": row.get("online") if type(row.get("online")) is bool else None})
    return {"methods": dict(methods), "outcomes": dict(outcomes), "http_statuses": dict(statuses),
            "ms_by_method": {method: distribution(values) for method, values in timings.items()},
            "browser_events": dict(browser_events), "dropped_probes": integer(trace.get("droppedProbes"), 0, 10**9),
            "dropped_events": integer(trace.get("droppedEvents"), 0, 10**9),
            "server_received": received if receipts is not None else None,
            "server_received_client_failed": received_failed if receipts is not None else None,
            "server_not_observed": not_observed if receipts is not None else None,
            "last_probes": details[-6:], "last_browser_events": event_details[-6:]}


@dataclass(frozen=True)
class Report:
    """Raw input stays private; only allowlisted numeric/enum fields leave analysis."""
    data: dict
    received: datetime
    key: tuple
    kind: str


class ReportReader:
    """Read the server envelope or a bare exported schema-1 report, bounded on disk."""
    @staticmethod
    def read(path):
        if path.is_symlink():
            raise ValueError("symlink")
        with path.open("rb") as stream:
            raw = stream.read(MAX_FILE_BYTES + 1)
        if len(raw) > MAX_FILE_BYTES:
            raise ValueError("oversized")
        obj = json.loads(raw, parse_constant=lambda _: None)
        if not isinstance(obj, dict):
            raise ValueError("not an object")
        data = obj.get("report", obj)
        if (not isinstance(data, dict) or type(data.get("schema")) is not int or data["schema"] != 1
                or not isinstance(data.get("version"), str) or not VERSION.fullmatch(data["version"])
                or data.get("format") not in ("wav", "m4a")
                or not integer(data.get("durationSeconds"), 10, 600)
                or data["durationSeconds"] % 5 or not isinstance(data.get("log"), str)):
            raise ValueError("invalid report")
        fallback = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
        received = timestamp(obj.get("receivedAt"), timestamp(data.get("sentAt"), fallback))
        client, run = data.get("clientId"), data.get("runId")
        key = (("run", client, run) if all(isinstance(x, str) and ID.fullmatch(x) for x in (client, run))
               else ("file", str(path)))
        kind = data.get("reportKind")
        if kind not in ("start", "checkpoint", "final"):
            kind = "legacy"
        return Report(data, received, key, kind)

    def latest(self, directory, limit):
        """Latest distinct sessions; prefer a final over start/checkpoint of same run."""
        paths = sorted((p for p in directory.glob("*.json") if p.is_file() and not p.is_symlink()),
                       key=lambda p: p.stat().st_mtime, reverse=True)
        grouped = {}
        invalid = 0
        for path in paths[:MAX_FILES]:
            try:
                report = self.read(path)
            except (OSError, ValueError, RecursionError, OverflowError):
                invalid += 1
                continue
            previous = grouped.get(report.key)
            def priority(r):
                if tuple(map(int, r.data["version"].split("."))) >= (0, 0, 14):
                    return (True, timestamp(r.data.get("sentAt"), r.received), r.received)
                return (r.kind in ("final", "legacy"), r.received, r.received)
            if previous is None or priority(report) > priority(previous):
                grouped[report.key] = report
        ranked = sorted(grouped.values(), key=lambda r: r.received, reverse=True)
        return ranked[:limit], {"scanned": min(len(paths), MAX_FILES), "invalid": invalid,
                                "runs": len(grouped), "scan_limited": len(paths) > MAX_FILES}


@dataclass
class Block:
    index: int
    tracks: dict = field(default_factory=dict)
    metrics: dict = field(default_factory=dict)
    interruption: dict | None = None

    def completed_summary(self, completed, expected, byte_count, fetch, decode, total):
        # Track phases may be absent after log truncation; never infer missing timings.
        self.metrics = {"tracks": completed, "bytes": byte_count,
                        "fetch_ms": fetch, "decode_ms": decode, "loader_ms": total}
        if completed == expected and set(self.tracks) == set(range(1, expected + 1)):
            self.metrics["headers_ms"] = sum(t["headers_ms"] for t in self.tracks.values())
            self.metrics["body_ms"] = sum(t["body_ms"] for t in self.tracks.values())

    def detail(self):
        row = {"block": self.index, **self.metrics}
        if self.interruption:
            row["interruption"] = self.interruption
            slow = sorted(self.tracks.items(), key=lambda t: t[1]["fetch_ms"], reverse=True)[:2]
            row["slow_tracks"] = [{"track": i, **data} for i, data in slow]
        return row


class RunAnalyzer:
    """Parse known v0.0.5–v0.0.8 block log grammar, never extrapolate missing data."""
    def __init__(self, report):
        self.report = report
        self.blocks = {}
        self.startup = []
        self.selected = None
        self.target = None
        self.ended = None
        self.failures = {}
        self.http = set()
        self.pauses = 0
        self.resumes = 0
        self.errors = set()

    def block(self, number):
        return self.blocks.setdefault(number, Block(number))

    def parse(self):
        for raw in self.report.data["log"].splitlines():
            line = PREFIX.sub("", raw)
            if m := TRACK.match(line):
                b, t, count = map(int, m.group(1, 2, 3))
                if not (1 <= b <= 120 and 1 <= t <= count <= 16):
                    continue
                # First block can be downloaded more than once during format selection.
                if t == 1:
                    self.blocks[b] = Block(b)
                self.block(b).tracks[t] = dict(zip(
                    ("headers_ms", "body_ms", "fetch_ms", "decode_ms", "track_ms"),
                    map(float, m.group(4, 5, 6, 7, 8))))
            elif m := SUMMARY.match(line):
                b, done, count, byte_count = map(int, m.group(1, 2, 3, 4))
                if 1 <= b <= 120 and 1 <= done <= count <= 16:
                    block = self.block(b)
                    block.completed_summary(done, count, byte_count, *map(float, m.group(5, 6, 7)))
                    if extended := PARALLEL_SUMMARY.search(line):
                        block.metrics["http_wall_ms"] = float(extended[1])
                        block.metrics["peak_encoded_bytes"] = int(extended[3])
            elif m := ENGINE.match(line):
                b = int(m[1])
                if 1 <= b <= 120:
                    self.block(b).metrics["engine_ms"] = round(float(m[3])*1000, 1)
            elif m := SCHEDULE.match(line):
                b = int(m[1])
                if 1 <= b <= 120:
                    self.block(b).metrics["scheduled_lead_ms"] = round(float(m[3])*1000, 1)
            elif m := PCM.match(line):
                b = int(m[1])
                if 1 <= b <= 120:
                    self.block(b).metrics["pcm_scan_ms"] = float(m[2])
                    self.block(b).metrics["invalid_samples"] = sum(map(int, re.findall(r"\binvalid=(\d+)\b", line)))
            elif m := ABORT.match(line):
                b = int(m[1])
                if 1 <= b <= 120:
                    phase = m[5] if m[5] in ("headers", "body", "decode", "queued", "headers-validation",
                              "body-validation", "decoded-validation") else None
                    self.block(b).interruption = {"kind": m[2], "track": int(m[3]) if m[3] else None,
                        "phase": phase, "phase_ms": float(m[6]) if m[6] else None,
                        "tracks_complete": int(m[7]), "tracks_expected": int(m[8]), "elapsed_ms": float(m[9])}
            elif m := UNDERRUN.match(line):
                self.failures[int(m[1])] = float(m[2])
            elif m := STARTUP.match(line):
                if len(self.startup) < 6:
                    self.startup.append({"format": m[1].lower(), "ms": float(m[2])})
            elif m := SELECT.match(line):
                self.selected = m[1].lower()
                self.target = integer(int(m[2]), 2, 4)
            elif m := PREBUFFER.match(line):
                self.target = integer(int(m[1]), 2, 4)
            elif m := END.match(line):
                self.ended = integer(int(m[2]), 0, 120)
            elif line.startswith("Paused at audio clock "):
                self.pauses += 1
            elif line.startswith("Resumed at audio clock "):
                self.resumes += 1
            if "M4A alignment probe failed:" in line:
                self.errors.add("aac_probe_failed")
            if "WAV startup failed;" in line:
                self.errors.add("wav_startup_failed")
            if "AAC startup failed;" in line:
                self.errors.add("aac_startup_failed")
            if "Wrong decoded format" in line or "M4A decoded grid:" in line:
                self.errors.add("decoded_grid_error")
            self.http.update(map(int, HTTP.findall(line)))
        return self

    def summary(self, detail_limit=3, receipts=None):
        data = self.report.data
        state = data.get("finalState")
        state = state if isinstance(state, dict) else {}
        error = state.get("error")
        if isinstance(error, str):
            if m := UNDERRUN.match(error):
                self.failures[int(m[1])] = float(m[2])
            self.http.update(map(int, HTTP.findall(error)))
        outcome = state.get("state")
        if outcome not in ("ended", "error", "stopped", "playing", "buffering", "disposed", "idle"):
            outcome = "unknown"
        # A start/checkpoint can never establish a final successful outcome.
        if self.report.kind in ("start", "checkpoint"):
            outcome = "incomplete"
        expected = data["durationSeconds"] // 5
        seeks = integer(state.get("seekCount"), 0, 10**9)
        if seeks is None and tuple(map(int, data["version"].split("."))) < (0, 0, 10):
            seeks = 0
        completed = integer(state.get("completed"), 0, expected)
        if completed is None:
            completed = self.ended
        recovery_attempts = integer(state.get("recoveryAttempts"), 0, 10**9)
        recoveries = integer(state.get("recoveries"), 0, 10**9)
        retries = integer(data.get("httpRetries"), 0, 10**9)
        rearms = integer(state.get("recoveryRearms"), 0, 10**9)
        incident_attempts = integer(state.get("recoveryIncidentAttempts"), 0, 2)
        attempts_remaining = integer(state.get("recoveryAttemptsRemaining"), 0, 2)
        window_remaining = integer(state.get("recoveryWindowRemaining"), 0, 6)
        if tuple(map(int, data["version"].split("."))) < (0, 0, 11):
            recovery_attempts = recoveries = retries = 0
        raw_routes = state.get("trackRoutes")
        routes = raw_routes if (isinstance(raw_routes, list) and 1 <= len(raw_routes) <= 16
            and all(route in ("left", "centre", "right") for route in raw_routes)) else None
        network_incidents = integer(state.get("networkIncidents"), 0, 10**9)
        network_probes = integer(state.get("networkProbes"), 0, 10**9)
        network_seamless = integer(state.get("networkSeamless"), 0, 10**9)
        network_drains = integer(state.get("networkDrains"), 0, 10**9)
        network_wait_ms = finite(state.get("networkWaitMs"))
        underruns = integer(state.get("underruns"), 0, 120)
        if underruns is None and self.failures:
            underruns = len(self.failures)
        selected = self.selected
        if selected is None and integer(data.get("initialTarget"), 2, 4):
            selected = data["format"]
        if selected and selected != data["format"]:
            self.errors.add("format_metadata_conflict")
            selected = None
        capacity = integer(state.get("capacity"), 2, 4) or integer(data.get("initialTarget"), 2, 4) or self.target
        if tuple(map(int, data["version"].split("."))) < (0, 0, 8):
            # Older player used the configured format and two-block ceiling.
            capacity = capacity or 2
            if completed or any("engine_ms" in b.metrics for b in self.blocks.values()):
                selected = data["format"]
        # Only blocks actually accepted by the engine count toward preparation
        # distributions. Rejected startup format and interrupted partial blocks
        # are separate evidence, not successful samples.
        accepted = [b for b in self.blocks.values() if "engine_ms" in b.metrics]
        keys = ("headers_ms", "body_ms", "fetch_ms", "http_wall_ms", "decode_ms", "loader_ms",
                "engine_ms", "pcm_scan_ms", "scheduled_lead_ms")
        metrics = {key: distribution(b.metrics.get(key) for b in accepted) for key in keys}
        adaptive = state.get("adaptiveBuffer") if type(state.get("adaptiveBuffer")) is bool else None
        initial_capacity = (integer(state.get("bufferInitialTarget"), 2, 4)
                            if adaptive else None) or integer(data.get("initialTarget"), 2, 4) or capacity
        # Use the initial prebuffer, not a final adaptive target, to exclude startup.
        renewal = [b for b in accepted if initial_capacity is not None and b.index > initial_capacity]
        decisions = []
        raw = state.get("bufferChanges")
        if isinstance(raw, list):
            for item in raw[-32:]:
                if not isinstance(item, dict):
                    continue
                old, new = integer(item.get("from"), 2, 4), integer(item.get("to"), 2, 4)
                reason = item.get("reason")
                if old is None or new is None or abs(new-old) != 1 or reason not in (
                    "network-incident", "low-lead", "slow-load", "stable-playback"):
                    continue
                decisions.append({"from":old,"to":new,"reason":reason,
                    "load_ms":finite(item.get("loadMs")),"lead_ms":finite(item.get("leadMs"))})
        renewal_metrics = {key: distribution(b.metrics.get(key) for b in renewal)
                           for key in ("fetch_ms", "http_wall_ms", "decode_ms", "engine_ms")}
        track_fetch = distribution(t["fetch_ms"] for b in accepted for t in b.tracks.values())
        track_decode = distribution(t["decode_ms"] for b in accepted for t in b.tracks.values())
        anomaly_ids = list(self.failures)
        anomaly_ids += [b.index for b in self.blocks.values() if b.interruption and b.index not in anomaly_ids]
        anomaly_ids += [b.index for b in sorted(accepted, key=lambda b: b.metrics["engine_ms"], reverse=True)
                        if b.index not in anomaly_ids and b.metrics["engine_ms"] >= 4950]
        details = []
        for b in anomaly_ids[:detail_limit]:
            row = self.blocks.get(b, Block(b)).detail()
            if b in self.failures:
                row["underrun_lead_ms"] = self.failures[b]
            details.append(row)
        peak = finite(state.get("peakPcmBytes"))
        invalid = [b.metrics["invalid_samples"] for b in accepted if "invalid_samples" in b.metrics]
        dropped = integer(data.get("droppedLines"), 0, 10**9)
        return {"received_utc": self.report.received.isoformat(timespec="seconds"), "version": data["version"],
                "kind": self.report.kind, "outcome": outcome, "reported_format": data["format"],
                "selected_format": selected, "capacity_blocks": capacity,
                "adaptive_buffer": adaptive, "initial_capacity_blocks": initial_capacity,
                "buffer_target": integer(state.get("bufferTarget"), 2, 4),
                "buffer_grows": integer(state.get("bufferGrows"), 0, 10**9),
                "buffer_shrinks": integer(state.get("bufferShrinks"), 0, 10**9),
                "buffer_changes": decisions, "buffer_changes_dropped": integer(state.get("bufferChangesDropped"), 0, 10**9),
                "parallel": data.get("parallel") if type(data.get("parallel")) is int and data["parallel"] in (1,2,4,8) else (1 if tuple(map(int,data["version"].split("."))) < (0,0,9) else None),
                "test_mode": data.get("testMode") if type(data.get("testMode")) is bool else None,
                "peak_encoded_batch_bytes": max((b.metrics["peak_encoded_bytes"] for b in accepted if "peak_encoded_bytes" in b.metrics),default=None),
                "elapsed_s": finite(state.get("elapsed")), "duration_s": data["durationSeconds"],
                "blocks_completed": completed, "blocks_expected": expected, "underruns": underruns,
                "seek_count": seeks, "recovery_attempts": recovery_attempts, "recoveries": recoveries,
                "http_retries": retries, "recovery_rearms": rearms, "recovery_incident_attempts": incident_attempts,
                "recovery_attempts_remaining": attempts_remaining, "recovery_window_remaining": window_remaining,
                "score": score_summary(data), "connectivity": connectivity_summary(data, receipts), "manual_reconnects": integer(state.get("manualReconnects"), 0, 10**9),
                "stereo_available": state.get("stereoAvailable") if type(state.get("stereoAvailable")) is bool else None,
                "track_routes": routes,
                "prepared_before_play": state.get("preparedBeforePlay") if type(state.get("preparedBeforePlay")) is bool else None,
                "preparation_ms": finite(state.get("preparationMs")),
                "network_discovery_timeouts": integer(state.get("networkDiscoveryTimeouts"), 0, 10**9),
                "network_rebuild_timeouts": integer(state.get("networkRebuildTimeouts"), 0, 10**9),
                "network_incidents":network_incidents, "network_probes":network_probes,
                "network_seamless":network_seamless, "network_drains":network_drains, "network_wait_ms":network_wait_ms,
                "uninterrupted_end": outcome == "ended" and seeks == 0 and recovery_attempts == 0 and network_drains in (None,0) and completed == expected and underruns == 0,
                "peak_pcm_mib": round(peak / 1048576, 2) if peak is not None and peak >= 0 else None,
                "pcm_diagnostics": data.get("audioDiagnostics") if type(data.get("audioDiagnostics")) is bool else None,
                "invalid_samples_observed": sum(invalid) if invalid else None, "dropped_lines": dropped,
                "pause_events_observed": self.pauses, "resume_events_observed": self.resumes,
                "accepted_blocks_observed": len(accepted), "startup": self.startup,
                "block_ms": metrics, "renewal_block_ms": renewal_metrics,
                "track_fetch_ms": track_fetch, "track_decode_ms": track_decode,
                "underrun_lead_ms": distribution(self.failures.values()), "http_statuses": sorted(self.http),
                "error_categories": sorted(self.errors), "details": details}


def render_compact(result):
    """Short human-readable report, including numeric anomaly evidence only."""
    def value(x):
        return "?" if x is None else str(x)
    lines = [f"Reports scanned={result['scanned']}, invalid={result['invalid']}, distinct runs={result['runs']}, scan limited={result['scan_limited']}.",
             "Counts and percentiles reflect retained observations only. fetch_ms is summed track service; http_wall_ms is elapsed HTTP batch time. '?' means unknown."]
    for i, row in enumerate(result["sessions"], 1):
        lines.append(f"#{i} {row['received_utc']} v{row['version']} {row['kind']}/{row['outcome']} "
                     f"format={value(row['selected_format'])} (reported={row['reported_format']}) "
                     f"buffer={value(row['capacity_blocks'])} blocks, HTTP parallel={value(row['parallel'])}, "
                     f"completed={value(row['blocks_completed'])}/{row['blocks_expected']}, "
                     f"elapsed={value(row['elapsed_s'])}/{row['duration_s']} s, "
                     f"underruns={value(row['underruns'])}, peak={value(row['peak_pcm_mib'])} MiB, "
                     f"PCM={value(row['pcm_diagnostics'])}, dropped={value(row['dropped_lines'])}, "
                     f"pauses/resumes observed={row['pause_events_observed']}/{row['resume_events_observed']}.")
        if row["seek_count"]:
            lines.append(f"  Navigation run: seeks={row['seek_count']}; elapsed is position, completed counts distinct fully played blocks. Not an uninterrupted endurance result; repeated block timings may be incomplete.")
        if row["recovery_attempts"] or row["recoveries"] or row["http_retries"]:
            lines.append(f"  HTTP retries={value(row['http_retries'])}, recoveries={value(row['recoveries'])}/{value(row['recovery_attempts'])}; a recovery run is not uninterrupted.")
        if row["recovery_rearms"] is not None:
            lines.append(f"  Recovery budget: rearms={row['recovery_rearms']}, incident attempts={value(row['recovery_incident_attempts'])}, available={value(row['recovery_attempts_remaining'])}, rolling-window available={value(row['recovery_window_remaining'])}.")
        if row["adaptive_buffer"] is not None:
            lines.append(f"  Adaptive={row['adaptive_buffer']}; initial={value(row['initial_capacity_blocks'])}, target={value(row['buffer_target'])}, grows={value(row['buffer_grows'])}, shrinks={value(row['buffer_shrinks'])}, discarded decisions={value(row['buffer_changes_dropped'])}.")
            for decision in row["buffer_changes"][-6:]:
                lines.append("  Buffer decision: " + json.dumps(decision,separators=(",",":")))
        if row["score"] is not None:
            score = row["score"]
            lines.append(f"  Score demo={score['demo']}; actions={score['counts']}; discarded={value(score['dropped'])}.")
            for event in score["events"][-4:]:
                lines.append("  Score event: "+json.dumps(event,separators=(",",":"),allow_nan=False))
        if row["track_routes"] is not None:
            lines.append(f"  Stereo available={value(row['stereo_available'])}; track routes={row['track_routes']}.")
        if row["prepared_before_play"] is not None:
            lines.append(f"  Prepared before Play={row['prepared_before_play']}; preparation ms={value(row['preparation_ms'])}.")
        if row["network_discovery_timeouts"] is not None:
            lines.append(f"  Network timeouts: discovery={row['network_discovery_timeouts']}, reconstruction={value(row['network_rebuild_timeouts'])}.")
        if row["network_incidents"]:
            lines.append(f"  Network: incidents={row['network_incidents']}, probes={value(row['network_probes'])}, seamless={value(row['network_seamless'])}, buffer drains={value(row['network_drains'])}, incident wall ms={value(row['network_wait_ms'])}.")
        if row["connectivity"] is not None:
            c = row["connectivity"]
            lines.append(f"  Connectivity: manual reconnects={value(row['manual_reconnects'])}; browser events={c['browser_events']}; outcomes={c['outcomes']}; "
                         f"receipts observed={value(c['server_received'])}, observed/client failed={value(c['server_received_client_failed'])}, not observed={value(c['server_not_observed'])}; dropped={value(c['dropped_probes'])}/{value(c['dropped_events'])}.")
            for event in c["last_browser_events"]:
                lines.append("  browser: " + json.dumps(event, separators=(",", ":"), allow_nan=False))
            for probe in c["last_probes"]:
                lines.append("  probe: " + json.dumps(probe, separators=(",", ":"), allow_nan=False))
        if row["startup"]:
            lines.append("  startup: " + ", ".join(f"{x['format']} {x['ms']:.0f} ms" for x in row["startup"]))
        for title, stats in [(k, row["block_ms"][k]) for k in
                             ("headers_ms", "body_ms", "fetch_ms", "http_wall_ms", "decode_ms", "engine_ms", "pcm_scan_ms", "scheduled_lead_ms")] + [
                             ("renewal_engine_ms", row["renewal_block_ms"]["engine_ms"]),
                             ("track_fetch_ms", row["track_fetch_ms"]), ("track_decode_ms", row["track_decode_ms"])]:
            if stats["n"]:
                lines.append(f"  {title}: n={stats['n']} mean={stats['mean']} min={stats['min']} max={stats['max']} p50/p95/p99={stats['p50']}/{stats['p95']}/{stats['p99']}")
        if row["http_statuses"] or row["error_categories"]:
            lines.append(f"  HTTP={row['http_statuses']} categories={row['error_categories']}")
        for detail in row["details"]:
            lines.append("  block evidence: "+json.dumps(detail, separators=(",", ":"), allow_nan=False))
    if not result["sessions"]:
        lines.append("No valid reports found.")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log-dir", type=Path, default=Path.home() / "OpenStageMix-Practice-logs")
    parser.add_argument("--latest", type=int, choices=range(1, 21), default=3, metavar="1..20")
    parser.add_argument("--details", type=int, choices=range(0, 6), default=3, metavar="0..5")
    parser.add_argument("--json", action="store_true", help="Machine-readable compact summary (no raw logs)")
    args = parser.parse_args(argv)
    if not args.log_dir.is_dir():
        print("Diagnostic directory not found. Pass --log-dir from the server command.", file=sys.stderr)
        return 2
    reports, counts = ReportReader().latest(args.log_dir, args.latest)
    receipts = read_probe_receipts(args.log_dir)
    result = {**counts, "sessions": [RunAnalyzer(report).parse().summary(args.details, receipts) for report in reports]}
    print(json.dumps(result, separators=(",", ":"), allow_nan=False) if args.json else render_compact(result))
    return 0 if reports else 1


if __name__ == "__main__":
    sys.exit(main())

