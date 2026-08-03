#!/usr/bin/env python3
"""Tests for the billable report engine. Run: python3 tests/test_billable.py"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import billable  # noqa: E402

TZ = timezone(timedelta(hours=0))


def ev(ts, session="s1", cwd="/home/u/work/acme-api", event="PostToolUse"):
    return {
        "ts": ts.isoformat(timespec="seconds"),
        "event": event,
        "session_id": session,
        "cwd": cwd,
        "project": Path(cwd).name,
        "_ts": ts,
    }


def t(h, m=0):
    return datetime(2026, 8, 1, h, m, tzinfo=TZ)


class IntervalTests(unittest.TestCase):
    cfg = dict(billable.DEFAULT_CONFIG)

    def test_gap_splits_interval(self):
        events = [ev(t(9)), ev(t(9, 10)), ev(t(11)), ev(t(11, 5))]
        ivs = billable.build_intervals(events, self.cfg)
        self.assertEqual(len(ivs), 2)
        self.assertEqual((ivs[0]["end"] - ivs[0]["start"]).total_seconds(), 600)

    def test_overlapping_sessions_not_double_counted(self):
        # Two parallel sessions for the same client, 9:00-10:00 and 9:30-10:30.
        events = ([ev(t(9) + timedelta(minutes=m), "s1") for m in range(0, 61, 10)] +
                  [ev(t(9, 30) + timedelta(minutes=m), "s2") for m in range(0, 61, 10)])
        ivs = billable.build_intervals(events, self.cfg)
        union = billable.merge_union(ivs)
        self.assertEqual(union, 5400)  # 9:00-10:30 = 1.5h, not 2h

    def test_rounding_up_to_increment(self):
        self.assertAlmostEqual(billable.round_up_hours(3601, self.cfg), 1.1)
        self.assertAlmostEqual(billable.round_up_hours(3600, self.cfg), 1.0)

    def test_client_attribution(self):
        cfg = dict(self.cfg)
        cfg["clients"] = {"acme": {"rate": 150, "match": ["acme-*"]},
                          "globex": {"rate": 90, "match": ["/home/u/globex"]}}
        self.assertEqual(billable.client_for("acme-api", "/x/acme-api", cfg), "acme")
        self.assertEqual(billable.client_for("site", "/home/u/globex/site", cfg), "globex")
        self.assertEqual(billable.client_for("misc", "/tmp/misc", cfg), "misc")

    def test_client_switch_splits_interval(self):
        events = [ev(t(9), cwd="/w/acme-api"), ev(t(9, 5), cwd="/w/globex-web")]
        ivs = billable.build_intervals(events, self.cfg)
        self.assertEqual(len(ivs), 2)


class EndToEndTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = dict(os.environ, BILLABLE_HOME=self.tmp.name)
        self.script = str(Path(__file__).resolve().parent.parent / "scripts" / "billable.py")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cmd(self, *args, stdin=""):
        return subprocess.run([sys.executable, self.script, *args],
                              input=stdin, capture_output=True, text=True,
                              env=self.env, timeout=30)

    def test_log_and_report_round_trip(self):
        payload = json.dumps({"hook_event_name": "UserPromptSubmit",
                              "session_id": "abc", "cwd": "/w/acme-api"})
        res = self.run_cmd("log", stdin=payload)
        self.assertEqual(res.returncode, 0)
        month = date.today().strftime("%Y-%m")
        logfile = Path(self.tmp.name) / f"events-{month}.jsonl"
        self.assertTrue(logfile.exists())
        row = json.loads(logfile.read_text().strip())
        self.assertEqual(row["event"], "UserPromptSubmit")
        self.assertEqual(row["project"], "acme-api")

        report = self.run_cmd("report", "today")
        self.assertEqual(report.returncode, 0)
        self.assertIn("acme-api", report.stdout)

    def test_log_never_fails_on_garbage(self):
        res = self.run_cmd("log", stdin="not json at all")
        self.assertEqual(res.returncode, 0)

    def test_export_csv_shape(self):
        payload = json.dumps({"hook_event_name": "SessionStart",
                              "session_id": "abc", "cwd": "/w/acme-api"})
        self.run_cmd("log", stdin=payload)
        res = self.run_cmd("export", "today")
        self.assertEqual(res.returncode, 0)
        lines = res.stdout.strip().splitlines()
        self.assertEqual(lines[0].split(",")[0], "date")
        self.assertEqual(len(lines), 2)

    def test_heartbeat_throttle(self):
        payload = json.dumps({"hook_event_name": "PostToolUse",
                              "session_id": "abc", "cwd": "/w/acme-api"})
        self.run_cmd("log", stdin=payload)
        self.run_cmd("log", stdin=payload)  # within throttle window → dropped
        month = date.today().strftime("%Y-%m")
        logfile = Path(self.tmp.name) / f"events-{month}.jsonl"
        self.assertEqual(len(logfile.read_text().strip().splitlines()), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
