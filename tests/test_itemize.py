#!/usr/bin/env python3
"""Tests for prompt capture, itemization, and LLM-description annotation."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import billable  # noqa: E402


class ItemizeTests(unittest.TestCase):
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

    def log(self, event="UserPromptSubmit", session="s1", cwd="/w/acme-api", **extra):
        payload = {"hook_event_name": event, "session_id": session, "cwd": cwd}
        payload.update(extra)
        return self.run_cmd("log", stdin=json.dumps(payload))

    def month_file(self):
        return Path(self.tmp.name) / f"events-{date.today():%Y-%m}.jsonl"

    def last_row(self):
        return json.loads(self.month_file().read_text().strip().splitlines()[-1])

    # ---- capture

    def test_prompt_text_captured(self):
        self.log(prompt_text="Fix the login bug in auth.py")
        self.assertEqual(self.last_row()["prompt"], "Fix the login bug in auth.py")

    def test_prompt_whitespace_normalized_and_truncated(self):
        self.log(prompt_text="a\n\n" + "b" * 500)
        prompt = self.last_row()["prompt"]
        self.assertTrue(prompt.startswith("a b"))
        self.assertEqual(len(prompt), 240)
        self.assertTrue(prompt.endswith("…"))

    def test_prompt_capture_disabled_by_config(self):
        Path(self.tmp.name, "config.json").write_text(
            json.dumps({"log_prompts": False}))
        self.log(prompt_text="secret client matter")
        self.assertNotIn("prompt", self.last_row())

    def test_tool_name_captured_on_heartbeat(self):
        self.log(event="PostToolUse", tool_name="Bash")
        self.assertEqual(self.last_row()["tool"], "Bash")

    # ---- itemize

    def seed_activity(self):
        self.log(prompt_text="Build the CSV exporter")
        self.log(event="PostToolUse", tool_name="Edit")

    def test_itemize_lists_prompts_and_tools(self):
        self.seed_activity()
        out = self.run_cmd("itemize", "today").stdout
        self.assertIn("prompt: Build the CSV exporter", out)
        self.assertIn("Edit×1", out)
        self.assertIn("client=acme-api", out)

    def test_itemize_json_has_stable_keys(self):
        self.seed_activity()
        data = json.loads(self.run_cmd("itemize", "today", "--json").stdout)
        self.assertEqual(len(data), 1)
        item = data[0]
        self.assertTrue(item["key"].startswith("s1:"))
        self.assertEqual(item["prompts"], ["Build the CSV exporter"])
        self.assertEqual(item["tools"], {"Edit": 1})
        self.assertEqual(item["description"], "")

    # ---- annotate round trip

    def test_annotate_then_visible_everywhere(self):
        self.seed_activity()
        key = json.loads(self.run_cmd("itemize", "today", "--json").stdout)[0]["key"]
        res = self.run_cmd("annotate",
                           stdin=json.dumps({key: "Implemented CSV  export"}))
        self.assertEqual(res.returncode, 0)
        self.assertIn("Saved 1 description", res.stdout)

        # normalized whitespace stored
        notes = json.loads(Path(self.tmp.name, "notes.json").read_text())
        self.assertEqual(notes[key], "Implemented CSV export")

        self.assertIn("description: Implemented CSV export",
                      self.run_cmd("itemize", "today").stdout)
        self.assertIn("↳ Implemented CSV export",
                      self.run_cmd("audit", "today").stdout)
        items_csv = self.run_cmd("export", "today", "--items").stdout
        self.assertIn("Implemented CSV export", items_csv)
        self.assertEqual(items_csv.splitlines()[0],
                         "date,start,end,client,project,hours,description")

    def test_annotate_merges_without_clobbering(self):
        self.run_cmd("annotate", stdin=json.dumps({"k1": "first"}))
        self.run_cmd("annotate", stdin=json.dumps({"k2": "second"}))
        notes = json.loads(Path(self.tmp.name, "notes.json").read_text())
        self.assertEqual(notes, {"k1": "first", "k2": "second"})

    def test_annotate_rejects_garbage(self):
        self.assertEqual(self.run_cmd("annotate", stdin="not json").returncode, 1)
        self.assertEqual(self.run_cmd("annotate", stdin='["a list"]').returncode, 1)

    def test_annotate_skips_empty_descriptions(self):
        res = self.run_cmd("annotate", stdin=json.dumps({"k1": "  ", "k2": "ok"}))
        self.assertIn("Saved 1 description", res.stdout)

    def test_export_items_empty_range_is_header_only(self):
        out = self.run_cmd("export", "yesterday", "--items").stdout
        self.assertEqual(len(out.strip().splitlines()), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
