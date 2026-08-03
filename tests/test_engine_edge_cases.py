#!/usr/bin/env python3
"""Edge-case tests for the billable engine. Run: python3 tests/test_engine_edge_cases.py"""

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import billable  # noqa: E402

TZ = timezone(timedelta(hours=0))


def ev(ts, session="s1", cwd="/w/acme-api", event="PostToolUse"):
    return {
        "ts": ts.isoformat(timespec="seconds"),
        "event": event,
        "session_id": session,
        "cwd": cwd,
        "project": Path(cwd).name if cwd else "",
        "_ts": ts,
    }


def t(h, m=0, s=0, day=1):
    return datetime(2026, 8, day, h, m, s, tzinfo=TZ)


class ParseRangeTests(unittest.TestCase):
    def test_default_is_today(self):
        start, end = billable.parse_range([])
        self.assertEqual((start, end), (date.today(), date.today()))

    def test_yesterday(self):
        start, end = billable.parse_range(["yesterday"])
        self.assertEqual(start, date.today() - timedelta(days=1))
        self.assertEqual(start, end)

    def test_week_is_seven_days_inclusive(self):
        start, end = billable.parse_range(["week"])
        self.assertEqual((end - start).days, 6)
        self.assertEqual(end, date.today())

    def test_month_starts_on_first(self):
        start, end = billable.parse_range(["month"])
        self.assertEqual(start.day, 1)
        self.assertEqual(start.month, end.month)

    def test_explicit_range(self):
        start, end = billable.parse_range(["2026-01-15..2026-02-03"])
        self.assertEqual(start, date(2026, 1, 15))
        self.assertEqual(end, date(2026, 2, 3))

    def test_single_date(self):
        start, end = billable.parse_range(["2026-03-01"])
        self.assertEqual(start, end)
        self.assertEqual(start, date(2026, 3, 1))

    def test_garbage_raises_value_error(self):
        with self.assertRaises(ValueError):
            billable.parse_range(["not-a-date"])


class MergeUnionTests(unittest.TestCase):
    def mk(self, spans):
        return [{"start": s, "end": e} for s, e in spans]

    def test_empty(self):
        self.assertEqual(billable.merge_union([]), 0.0)

    def test_single_zero_length(self):
        self.assertEqual(billable.merge_union(self.mk([(t(9), t(9))])), 0.0)

    def test_disjoint_sum(self):
        ivs = self.mk([(t(9), t(10)), (t(11), t(12))])
        self.assertEqual(billable.merge_union(ivs), 7200.0)

    def test_touching_endpoints_merge(self):
        ivs = self.mk([(t(9), t(10)), (t(10), t(11))])
        self.assertEqual(billable.merge_union(ivs), 7200.0)

    def test_fully_nested(self):
        ivs = self.mk([(t(9), t(12)), (t(10), t(11))])
        self.assertEqual(billable.merge_union(ivs), 3 * 3600.0)

    def test_identical_duplicates(self):
        ivs = self.mk([(t(9), t(10))] * 3)
        self.assertEqual(billable.merge_union(ivs), 3600.0)

    def test_unsorted_input(self):
        ivs = self.mk([(t(11), t(12)), (t(9), t(10)), (t(9, 30), t(11, 30))])
        self.assertEqual(billable.merge_union(ivs), 3 * 3600.0)


class RoundingTests(unittest.TestCase):
    def test_zero_seconds_bills_zero(self):
        self.assertEqual(billable.round_up_hours(0, billable.DEFAULT_CONFIG), 0.0)

    def test_one_second_bills_one_increment(self):
        self.assertAlmostEqual(
            billable.round_up_hours(1, billable.DEFAULT_CONFIG), 0.1)

    def test_fifteen_minute_increment(self):
        cfg = dict(billable.DEFAULT_CONFIG, round_to_minutes=15)
        self.assertAlmostEqual(billable.round_up_hours(16 * 60, cfg), 0.5)
        self.assertAlmostEqual(billable.round_up_hours(15 * 60, cfg), 0.25)

    def test_sixty_minute_increment(self):
        cfg = dict(billable.DEFAULT_CONFIG, round_to_minutes=60)
        self.assertAlmostEqual(billable.round_up_hours(3601, cfg), 2.0)

    def test_bogus_increment_clamped(self):
        cfg = dict(billable.DEFAULT_CONFIG, round_to_minutes=0)
        # falls back to 1-minute increments rather than dividing by zero
        self.assertAlmostEqual(billable.round_up_hours(59, cfg), 1 / 60)


class ClientAttributionTests(unittest.TestCase):
    def test_tilde_expansion_in_path_rule(self):
        cfg = dict(billable.DEFAULT_CONFIG)
        cfg["clients"] = {"acme": {"match": ["~/work/acme"]}}
        home = os.path.expanduser("~")
        self.assertEqual(
            billable.client_for("api", f"{home}/work/acme/api", cfg), "acme")

    def test_no_project_no_cwd_is_unassigned(self):
        self.assertEqual(
            billable.client_for("", "", billable.DEFAULT_CONFIG), "unassigned")

    def test_first_matching_client_wins(self):
        cfg = dict(billable.DEFAULT_CONFIG)
        cfg["clients"] = {"a": {"match": ["proj-*"]}, "b": {"match": ["proj-x"]}}
        self.assertEqual(billable.client_for("proj-x", "/w/proj-x", cfg), "a")

    def test_glob_does_not_match_substring(self):
        cfg = dict(billable.DEFAULT_CONFIG)
        cfg["clients"] = {"acme": {"match": ["acme-*"]}}
        self.assertEqual(billable.client_for("notacme-api", "/w/notacme-api", cfg),
                         "notacme-api")


class BuildIntervalTests(unittest.TestCase):
    cfg = dict(billable.DEFAULT_CONFIG)

    def test_unsorted_events_are_sorted_per_session(self):
        events = [ev(t(9, 10)), ev(t(9)), ev(t(9, 5))]
        ivs = billable.build_intervals(events, self.cfg)
        self.assertEqual(len(ivs), 1)
        self.assertEqual((ivs[0]["end"] - ivs[0]["start"]).total_seconds(), 600)

    def test_gap_exactly_at_threshold_does_not_split(self):
        events = [ev(t(9)), ev(t(9, 15))]
        self.assertEqual(len(billable.build_intervals(events, self.cfg)), 1)

    def test_gap_one_second_over_threshold_splits(self):
        events = [ev(t(9)), ev(t(9, 15, 1))]
        self.assertEqual(len(billable.build_intervals(events, self.cfg)), 2)

    def test_event_counts_tracked(self):
        events = [ev(t(9)), ev(t(9, 5)), ev(t(9, 10))]
        self.assertEqual(billable.build_intervals(events, self.cfg)[0]["events"], 3)

    def test_sessions_do_not_bridge_each_other(self):
        # Two sessions each with one event 5 min apart: two zero-length
        # intervals, not one 5-minute interval.
        events = [ev(t(9), "s1"), ev(t(9, 5), "s2")]
        ivs = billable.build_intervals(events, self.cfg)
        self.assertEqual(len(ivs), 2)
        self.assertEqual(billable.merge_union(ivs), 0.0)


class ConfigAndIoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env_patch = mock.patch.dict(os.environ, {"BILLABLE_HOME": self.tmp.name})
        self.env_patch.start()

    def tearDown(self):
        self.env_patch.stop()
        self.tmp.cleanup()

    def test_malformed_config_falls_back_to_defaults(self):
        Path(self.tmp.name, "config.json").write_text("{broken json")
        cfg = billable.load_config()
        self.assertEqual(cfg["gap_minutes"], billable.DEFAULT_CONFIG["gap_minutes"])

    def test_missing_config_uses_defaults(self):
        cfg = billable.load_config()
        self.assertEqual(cfg["round_to_minutes"], 6)

    def test_load_events_across_month_boundary(self):
        for month, day in (("2026-01", "2026-01-31"), ("2026-02", "2026-02-01")):
            row = {"ts": f"{day}T10:00:00+00:00", "event": "Stop",
                   "session_id": "s", "cwd": "/w/p", "project": "p"}
            Path(self.tmp.name, f"events-{month}.jsonl").write_text(
                json.dumps(row) + "\n")
        events = billable.load_events(date(2026, 1, 30), date(2026, 2, 2))
        self.assertEqual(len(events), 2)

    def test_load_events_skips_corrupt_lines(self):
        path = Path(self.tmp.name, "events-2026-01.jsonl")
        good = json.dumps({"ts": "2026-01-05T10:00:00+00:00", "event": "Stop",
                           "session_id": "s", "cwd": "/w/p", "project": "p"})
        path.write_text("garbage\n" + good + "\n{\"ts\": \"also-bad\"}\n")
        events = billable.load_events(date(2026, 1, 1), date(2026, 1, 31))
        self.assertEqual(len(events), 1)

    def test_events_outside_range_excluded(self):
        path = Path(self.tmp.name, "events-2026-01.jsonl")
        rows = [json.dumps({"ts": f"2026-01-{d:02d}T10:00:00+00:00", "event": "Stop",
                            "session_id": "s", "cwd": "/w/p", "project": "p"})
                for d in (1, 15, 31)]
        path.write_text("\n".join(rows) + "\n")
        events = billable.load_events(date(2026, 1, 10), date(2026, 1, 20))
        self.assertEqual(len(events), 1)


class CliBehaviorTests(unittest.TestCase):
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

    def log(self, event="UserPromptSubmit", session="s1", cwd="/w/acme-api"):
        return self.run_cmd("log", stdin=json.dumps(
            {"hook_event_name": event, "session_id": session, "cwd": cwd}))

    def test_heartbeat_allowed_after_throttle_expires(self):
        self.log(event="PostToolUse")
        stamp = Path(self.tmp.name, "state", "hb-s1")
        old = time.time() - billable.HEARTBEAT_THROTTLE_SECS - 5
        os.utime(stamp, (old, old))
        self.log(event="PostToolUse")
        month = date.today().strftime("%Y-%m")
        lines = Path(self.tmp.name, f"events-{month}.jsonl").read_text().splitlines()
        self.assertEqual(len(lines), 2)

    def test_non_heartbeat_events_never_throttled(self):
        for _ in range(3):
            self.log(event="UserPromptSubmit")
        month = date.today().strftime("%Y-%m")
        lines = Path(self.tmp.name, f"events-{month}.jsonl").read_text().splitlines()
        self.assertEqual(len(lines), 3)

    def test_session_end_reason_recorded(self):
        self.run_cmd("log", stdin=json.dumps(
            {"hook_event_name": "SessionEnd", "session_id": "s1",
             "cwd": "/w/p", "end_reason": "logout"}))
        month = date.today().strftime("%Y-%m")
        row = json.loads(
            Path(self.tmp.name, f"events-{month}.jsonl").read_text().strip())
        self.assertEqual(row["reason"], "logout")

    def test_missing_cwd_tolerated(self):
        res = self.run_cmd("log", stdin=json.dumps(
            {"hook_event_name": "Stop", "session_id": "s1"}))
        self.assertEqual(res.returncode, 0)
        report = self.run_cmd("report", "today")
        self.assertEqual(report.returncode, 0)
        self.assertIn("unassigned", report.stdout)

    def test_report_flags_overlap_note(self):
        base = datetime.now().astimezone().replace(hour=9, minute=0, second=0,
                                                   microsecond=0)
        for sess, offset in (("s1", 0), ("s2", 5)):
            for m in range(0, 31, 10):
                payload = {"hook_event_name": "UserPromptSubmit",
                           "session_id": sess, "cwd": "/w/acme-api"}
                self.run_cmd("log", stdin=json.dumps(payload))
                # rewrite ts to synthetic overlapping times
                month = date.today().strftime("%Y-%m")
                f = Path(self.tmp.name, f"events-{month}.jsonl")
                lines = f.read_text().splitlines()
                row = json.loads(lines[-1])
                row["ts"] = (base + timedelta(minutes=offset + m)).isoformat(
                    timespec="seconds")
                lines[-1] = json.dumps(row)
                f.write_text("\n".join(lines) + "\n")
        report = self.run_cmd("report", "today")
        self.assertIn("overlap was", report.stdout.replace("\n", " "))

    def test_export_covers_every_day_with_activity_only(self):
        self.log()
        res = self.run_cmd("export", "week")
        lines = res.stdout.strip().splitlines()
        self.assertEqual(len(lines), 2)  # header + today only

    def test_unknown_subcommand_exits_nonzero(self):
        res = self.run_cmd("frobnicate")
        self.assertEqual(res.returncode, 1)

    def test_init_is_idempotent(self):
        self.assertEqual(self.run_cmd("init").returncode, 0)
        first = Path(self.tmp.name, "config.json").read_text()
        self.assertEqual(self.run_cmd("init").returncode, 0)
        self.assertEqual(Path(self.tmp.name, "config.json").read_text(), first)


if __name__ == "__main__":
    unittest.main(verbosity=2)
