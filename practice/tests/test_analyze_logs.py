"""Deterministic diagnostics; no real recordings, logs or addresses."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
from analyze_logs import Report, ReportReader, RunAnalyzer, distribution, render_compact, connectivity_summary, read_probe_receipts


def sample(log, **updates):
    return {"schema": 1, "version": "0.0.8", "format": "m4a", "durationSeconds": 600,
            "log": log, "droppedLines": 0, "reportKind": "final", "initialTarget": 2,
            "clientId": "a"*32, "runId": "b"*32,
            "audioDiagnostics": False, "finalState": {"state": "error", "completed": 34,
                "underruns": 1, "capacity": 2, "elapsed": 169.92, "peakPcmBytes": 30720000},
            **updates}


def analyze(log, **updates):
    data = sample(log, **updates)
    return RunAnalyzer(Report(data, datetime(2026, 1, 1, tzinfo=timezone.utc),
                              ("test",), data["reportKind"])).parse().summary()


def tracks(block, count, fetch=150, decode=35):
    return "\n".join(f"[load] Block {block} track {i}/{count}: headers=50.0 ms; body={fetch-50}.0 ms; fetch={fetch}.0 ms; decode={decode}.0 ms; total={fetch+decode}.0 ms; bytes=82000; payload=4.00 Mbit/s." for i in range(1,count+1))


def loaded(block, count=16, fetch=2400, decode=560, engine=3.0):
    return (f"[load] Block {block} summary: {count}/{count} tracks; bytes=1312000; fetch={fetch}.0 ms; decode={decode}.0 ms; total={fetch+decode}.0 ms; payload=4.00 Mbit/s.\n"
            f"Block {block}/120 loaded in {engine:.2f} s; reserved 29.30 MiB PCM.\n"
            f"Block {block} scheduled at 0.150 s; lead 0.500 s; 16 sources.")


class AnalyzerTests(unittest.TestCase):
    def test_score_summary_allowlist(self):
        row = analyze("test", version="0.0.20", scoreDemo=True, scoreActivity={
            "counts":{"open":3,"automaticPage":1,"private":99,"seek":1},
            "events":[{"action":"automaticPage","page":2,"zoom":125,"seconds":24},
                      {"action":"seek","page":2,"zoom":75,"seconds":26},
                      {"action":"private","page":2,"zoom":100,"seconds":3}],
            "dropped":0})
        score = row["score"]
        self.assertTrue(score["demo"])
        self.assertEqual(score["counts"]["open"],3)
        self.assertEqual(len(score["events"]),2)
        self.assertEqual(score["events"][1],{"action":"seek","page":2,"zoom":75,"seconds":26})
        self.assertNotIn("private",json.dumps(score))
        self.assertIsNone(analyze("legacy")["score"])

    def test_connectivity_receipts_and_privacy(self):
        run = "b"*32
        data = sample("test", version="0.0.14", connectivity={"probes": [
            {"seq": 1, "method": "HEAD", "outcome": "timeout", "durationMs": 3000},
            {"seq": 2, "method": "GET", "outcome": "ok", "status": 200, "durationMs": 18},
            {"seq": 3, "method": "HEAD", "outcome": "network-error", "durationMs": 4}
        ], "events": [{"kind": "online", "online": True, "utc": "2026-01-01T00:00:00Z"}]})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertIsNone(read_probe_receipts(root))
            (root / "probe-receipts.jsonl").write_text("\n".join(json.dumps(
                {"runId": run, "seq": seq, "method": method}) for seq, method in [(1,"HEAD"),(2,"GET")]))
            c = connectivity_summary(data, read_probe_receipts(root))
            self.assertEqual((c["server_received"],c["server_received_client_failed"],c["server_not_observed"]), (2,1,1))
            self.assertEqual(c["browser_events"], {"online":1})
            self.assertEqual(c["outcomes"], {"HEAD:timeout":1,"GET:ok":1,"HEAD:network-error":1})
            self.assertNotIn(run,json.dumps(c))
            self.assertIsNone(connectivity_summary(data)["server_received"])

    def test_adaptive_report_uses_initial_capacity_and_allowlists_decisions(self):
        got = analyze(loaded(3), version="0.0.17", finalState={"state":"playing",
            "capacity":4,"adaptiveBuffer":True,"bufferInitialTarget":2,"bufferTarget":4,
            "bufferGrows":2,"bufferShrinks":0,"bufferChanges":[
                {"from":2,"to":3,"reason":"slow-load","loadMs":3100,"leadMs":1800},
                {"from":3,"to":4,"reason":"private-string"}]})
        self.assertEqual(got["initial_capacity_blocks"],2)
        self.assertEqual(got["capacity_blocks"],4)
        self.assertEqual(got["renewal_block_ms"]["engine_ms"]["n"],1)
        self.assertEqual(got["buffer_grows"],2)
        self.assertEqual(len(got["buffer_changes"]),1)
        self.assertNotIn("private-string",json.dumps(got))
        self.assertIsNone(analyze("legacy")["adaptive_buffer"])

    def test_stereo_routes_are_allowlisted(self):
        row = analyze("test", version="0.0.16", finalState={"state":"ended",
            "stereoAvailable":True,"trackRoutes":["left","centre","right"]})
        self.assertEqual(row["track_routes"],["left","centre","right"])
        self.assertIs(row["stereo_available"],True)
        bad = analyze("test", finalState={"trackRoutes":["private-name"]})
        self.assertIsNone(bad["track_routes"])
        self.assertIsNone(analyze("legacy")["track_routes"])

    def test_preparation_and_timeout_counters(self):
        got = analyze("test", version="0.0.15", finalState={"state":"error",
            "preparedBeforePlay":True, "preparationMs":1800,
            "networkDiscoveryTimeouts":0, "networkRebuildTimeouts":1})
        self.assertIs(got["prepared_before_play"],True)
        self.assertEqual(got["preparation_ms"],1800)
        self.assertEqual(got["network_discovery_timeouts"],0)
        self.assertEqual(got["network_rebuild_timeouts"],1)
        self.assertIsNone(analyze("legacy")["prepared_before_play"])

    def test_percentiles_and_missing_values(self):
        self.assertEqual(distribution([None]), {"n": 0})
        got = distribution([4, 1, 3, 2, None])
        self.assertEqual((got["n"], got["mean"], got["p50"], got["p95"], got["p99"]), (4, 2.5, 2, 4, 4))

    def test_real_log_grammar_for_underrun_and_partial_track(self):
        log = "\n".join([tracks(3, 16), loaded(3),
              tracks(35, 16).splitlines()[0],
              "[load] Block 35 track 2/16: headers=796.8 ms; body=737.9 ms; fetch=1534.7 ms; decode=34.0 ms; total=1568.7 ms; bytes=82000; payload=0.43 Mbit/s.",
              "[12:00:00.123 UTC] Underrun: next block 35 was not ready. Lead=-175.3 ms; minimum=50 ms.",
              "[load] Block 35 aborted: track 11/16 phase=headers for 496.6 ms; completed=10/16; elapsed=5176.5 ms."])
        got = analyze(log)
        self.assertEqual(got["selected_format"], "m4a")
        self.assertEqual(got["blocks_completed"], 34)
        self.assertEqual(got["block_ms"]["fetch_ms"]["mean"], 2400)
        self.assertEqual(got["block_ms"]["headers_ms"]["mean"], 800)
        self.assertEqual(got["renewal_block_ms"]["engine_ms"]["n"], 1)
        self.assertEqual(got["track_decode_ms"]["n"], 16)
        self.assertEqual(got["underrun_lead_ms"]["min"], -175.3)
        row = got["details"][0]
        self.assertEqual(row["block"], 35)
        self.assertEqual(row["interruption"]["tracks_complete"], 10)
        self.assertEqual(row["interruption"]["phase"], "headers")
        self.assertEqual(row["slow_tracks"][0]["fetch_ms"], 1534.7)

    def test_two_startup_attempts_not_double_counted(self):
        log = "\n".join([tracks(1,16,400), "[load] Block 1 summary: 16/16 tracks; bytes=7680704; fetch=6400.0 ms; decode=560.0 ms; total=6960.0 ms; payload=9.6 Mbit/s.",
            "Startup WAV: first block prepared in 6960 ms.", tracks(1,16),
            "Startup M4A: first block prepared in 2960 ms.", "Automatic format: M4A; initial PCM target=3 blocks.",
            loaded(1), "Prebuffer target: 3 blocks.", loaded(2)])
        got = analyze(log, initialTarget=3, finalState={"state":"playing","capacity":3})
        self.assertEqual(got["capacity_blocks"], 3)
        self.assertEqual(got["block_ms"]["fetch_ms"]["n"], 2)
        self.assertEqual(got["block_ms"]["fetch_ms"]["max"], 2400)
        self.assertEqual(got["track_fetch_ms"]["n"], 16)
        self.assertEqual(len(got["startup"]), 2)

    def test_incomplete_no_failure_assumed_and_truncation(self):
        got = analyze(loaded(3), reportKind="start", droppedLines=90,
                      finalState={"state":"playing", "capacity":3})
        self.assertEqual(got["outcome"], "incomplete")
        self.assertIsNone(got["underruns"])
        self.assertEqual(got["dropped_lines"], 90)
        self.assertEqual(got["block_ms"]["headers_ms"]["n"], 0)
        self.assertEqual(got["details"], [])

    def test_legacy_and_failed_startup(self):
        got = analyze("M4A alignment probe failed: Cannot load block 1, track 1: HTTP 404",
                      version="0.0.7", reportKind="legacy", initialTarget=None, finalState={"state":"error"})
        self.assertEqual(got["capacity_blocks"], 2)
        self.assertIsNone(got["selected_format"])
        self.assertEqual(got["http_statuses"], [404])
        self.assertEqual(got["error_categories"], ["aac_probe_failed"])

    def test_parallel_report_distinguishes_service_and_wall_time(self):
        log = loaded(3).replace("payload=4.00 Mbit/s.", "payload=4.00 Mbit/s; http_wall=800.0 ms; parallel=4; peak_encoded_bytes=328000.")
        got = analyze(log, version="0.0.9", parallel=4)
        self.assertEqual(got["parallel"], 4)
        self.assertEqual(got["block_ms"]["fetch_ms"]["mean"], 2400)
        self.assertEqual(got["block_ms"]["http_wall_ms"]["mean"], 800)
        self.assertEqual(got["peak_encoded_batch_bytes"], 328000)

    def test_seek_end_is_not_an_uninterrupted_run(self):
        got = analyze(loaded(120), version="0.0.10",
                      finalState={"state":"ended","completed":1,"elapsed":600,"seekCount":1,"underruns":0})
        self.assertEqual(got["seek_count"], 1)
        self.assertEqual(got["elapsed_s"], 600)
        self.assertFalse(got["uninterrupted_end"])
        self.assertEqual(got["blocks_completed"], 1)

    def test_recovery_end_is_not_uninterrupted_even_without_underrun(self):
        got = analyze(loaded(120), version="0.0.11", httpRetries=3,
                      finalState={"state":"ended","completed":120,"elapsed":600,"seekCount":0,
                                  "underruns":0,"recoveryAttempts":1,"recoveries":1})
        self.assertEqual(got["http_retries"], 3)
        self.assertEqual(got["recovery_attempts"], 1)
        self.assertEqual(got["recoveries"], 1)
        self.assertFalse(got["uninterrupted_end"])

    def test_cumulative_recoveries_can_exceed_incident_limit(self):
        got = analyze(loaded(120), version="0.0.12", httpRetries=4,
                      finalState={"state":"ended","completed":118,"elapsed":600,"seekCount":0,
                        "underruns":0,"recoveryAttempts":7,"recoveries":4,"recoveryRearms":3,
                        "recoveryIncidentAttempts":1,"recoveryAttemptsRemaining":1,"recoveryWindowRemaining":2})
        self.assertEqual(got["recovery_attempts"], 7)
        self.assertEqual(got["recoveries"], 4)
        self.assertEqual(got["recovery_rearms"], 3)
        self.assertEqual(got["recovery_attempts_remaining"], 1)
        self.assertFalse(got["uninterrupted_end"])

    def test_network_incident_metrics_and_seamless_end(self):
        state={"state":"ended","completed":120,"elapsed":600,"seekCount":0,
               "underruns":0,"recoveryAttempts":0,"recoveries":0,
               "networkIncidents":1,"networkProbes":3,"networkSeamless":1,
               "networkDrains":0,"networkWaitMs":4100}
        got=analyze(loaded(120),version="0.0.13",finalState=state)
        self.assertEqual(got["network_probes"],3)
        self.assertEqual(got["network_seamless"],1)
        self.assertEqual(got["network_wait_ms"],4100)
        self.assertTrue(got["uninterrupted_end"])
        state["networkDrains"]=1
        self.assertFalse(analyze(loaded(120),version="0.0.13",finalState=state)["uninterrupted_end"])

    def test_final_priority_and_privacy_cli(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            def save(name, report, ts):
                (root / name).write_text(json.dumps({"receivedAt":f"2026-01-01T12:00:{ts:02}Z",
                    "remoteAddress":"private-address", "report":report}), encoding="utf-8")
            save("start-secret.json", sample("private-file-name", reportKind="start"), 10)
            save("final-secret.json", sample(loaded(1)), 12)
            save("checkpoint-secret.json", sample("private-file-name", reportKind="checkpoint"), 14)
            save("other.json", sample("private-file-name", runId="c"*32, reportKind="start"), 16)
            (root / "broken.json").write_text("{")
            reports, counts = ReportReader().latest(root, 2)
            self.assertEqual([r.kind for r in reports], ["start", "final"])
            self.assertEqual(counts["invalid"], 1)
            result = subprocess.run([sys.executable, str(TOOLS / "analyze_logs.py"), "--log-dir", str(root),
                                     "--latest", "2", "--json"], capture_output=True, text=True, check=True)
            decoded = json.loads(result.stdout)
            self.assertEqual(len(decoded["sessions"]), 2)
            for secret in ("private-file-name", "private-address", "final-secret", "a"*32, "b"*32):
                self.assertNotIn(secret, result.stdout)
            self.assertNotIn("private", render_compact(decoded))
            self.assertLess(len(result.stdout), 8000)


if __name__ == "__main__":
    unittest.main()

