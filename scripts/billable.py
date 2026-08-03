#!/usr/bin/env python3
"""Billable — local-first billable-time tracking for Claude Code.

Subcommands:
  log                Read a hook event from stdin and append it to the event log.
  report  [range]    Billable-time report (today | yesterday | week | month | A..B).
  export  [range]    Invoice-ready CSV to stdout; --items for per-interval line items.
  audit   [range]    Interval-level evidence trail (session ids, start/end, event counts).
  itemize [range]    Intervals with prompts/tools evidence for LLM summarization (--json).
  annotate           Read {interval_key: description} JSON on stdin, save to notes.json.
  init               Write a starter config to ~/.claude/billable/config.json.

All data lives in ~/.claude/billable/ (override with BILLABLE_HOME). Nothing
is ever sent off-machine. Python 3.8+, stdlib only.
"""

import csv
import fnmatch
import io
import json
import os
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

HEARTBEAT_THROTTLE_SECS = 60  # min spacing between PostToolUse rows per session
DEFAULT_CONFIG = {
    "gap_minutes": 15,        # inactivity longer than this splits the interval
    "round_to_minutes": 6,    # per-client daily rounding increment (6 = 0.1h)
    "currency": "USD",
    "default_rate": 0,        # 0 = report hours only, no amounts
    "log_prompts": True,      # capture truncated prompt text for itemization
    "prompt_max_chars": 240,  # truncation limit for captured prompts
    "clients": {
        # "acme": {"rate": 150, "match": ["~/work/acme*", "acme-*"]}
    },
}


def data_home() -> Path:
    root = os.environ.get("BILLABLE_HOME")
    if root:
        return Path(root).expanduser()
    return Path.home() / ".claude" / "billable"


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    path = data_home() / "config.json"
    try:
        user = json.loads(path.read_text())
        cfg.update(user)
    except (OSError, ValueError):
        pass
    return cfg


def client_for(project: str, cwd: str, cfg: dict) -> str:
    """Attribute a project/cwd to a client via config match rules."""
    for name, spec in cfg.get("clients", {}).items():
        for pattern in spec.get("match", []):
            expanded = os.path.expanduser(pattern)
            if cwd and (cwd == expanded or cwd.startswith(expanded.rstrip("*"))
                        and "*" in pattern and fnmatch.fnmatch(cwd, expanded)):
                return name
            if cwd and not any(ch in pattern for ch in "*?[") and cwd.startswith(expanded):
                return name
            if project and fnmatch.fnmatch(project, pattern):
                return name
    return project or "unassigned"


# ---------------------------------------------------------------- log


def cmd_log() -> int:
    """Append one hook event. Must never block or fail the session."""
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        return 0
    try:
        event = payload.get("hook_event_name", "Unknown")
        session = payload.get("session_id", "unknown")
        cwd = payload.get("cwd", "") or ""
        home = data_home()
        (home / "state").mkdir(parents=True, exist_ok=True)

        if event == "PostToolUse":  # throttle the firehose to 1/min/session
            stamp = home / "state" / f"hb-{session}"
            try:
                if time.time() - stamp.stat().st_mtime < HEARTBEAT_THROTTLE_SECS:
                    return 0
            except OSError:
                pass
            stamp.touch()

        now = datetime.now().astimezone()
        row = {
            "ts": now.isoformat(timespec="seconds"),
            "event": event,
            "session_id": session,
            "cwd": cwd,
            "project": Path(cwd).name if cwd else "",
        }
        if event == "Notification":
            row["type"] = payload.get("notification_type", "")
        if event == "SessionEnd":
            row["reason"] = payload.get("end_reason", "")
        if event == "SessionStart":
            row["source"] = payload.get("source", "")
        if event == "PostToolUse":
            row["tool"] = payload.get("tool_name", "")
        if event == "UserPromptSubmit":
            cfg = load_config()
            if cfg.get("log_prompts", True):
                text = (payload.get("prompt_text") or payload.get("prompt") or "")
                limit = int(cfg.get("prompt_max_chars", 240))
                text = " ".join(text.split())
                if len(text) > limit:
                    text = text[:limit - 1] + "…"
                if text:
                    row["prompt"] = text

        out = home / f"events-{now:%Y-%m}.jsonl"
        with out.open("a") as fh:
            fh.write(json.dumps(row, separators=(",", ":")) + "\n")
    except Exception:
        pass  # never surface tracking errors into the session
    return 0


# ---------------------------------------------------------------- loading & intervals


def parse_range(args: list) -> tuple:
    today = date.today()
    spec = args[0] if args else "today"
    if spec == "today":
        return today, today
    if spec == "yesterday":
        d = today - timedelta(days=1)
        return d, d
    if spec == "week":
        return today - timedelta(days=6), today
    if spec == "month":
        return today.replace(day=1), today
    if ".." in spec:
        a, b = spec.split("..", 1)
        return date.fromisoformat(a), date.fromisoformat(b)
    d = date.fromisoformat(spec)
    return d, d


def load_events(start: date, end: date) -> list:
    home = data_home()
    events = []
    seen_months = set()
    d = start
    while d <= end:
        seen_months.add(f"{d:%Y-%m}")
        d += timedelta(days=28)
    seen_months.add(f"{end:%Y-%m}")
    for month in sorted(seen_months):
        path = home / f"events-{month}.jsonl"
        if not path.exists():
            continue
        for line in path.read_text().splitlines():
            try:
                row = json.loads(line)
                ts = datetime.fromisoformat(row["ts"])
                if start <= ts.date() <= end:
                    row["_ts"] = ts
                    events.append(row)
            except (ValueError, KeyError):
                continue
    events.sort(key=lambda r: r["_ts"])
    return events


def build_intervals(events: list, cfg: dict) -> list:
    """Chunk each session's events into activity intervals split at gaps.

    Returns [{start, end, session_id, client, project, events}]."""
    gap = timedelta(minutes=cfg.get("gap_minutes", 15))
    by_session = {}
    for row in events:
        by_session.setdefault(row["session_id"], []).append(row)

    intervals = []
    for session, rows in by_session.items():
        rows.sort(key=lambda r: r["_ts"])
        cur = None
        for row in rows:
            client = client_for(row.get("project", ""), row.get("cwd", ""), cfg)
            if cur is None or row["_ts"] - cur["end"] > gap or client != cur["client"]:
                if cur is not None:
                    intervals.append(cur)
                cur = {
                    "start": row["_ts"], "end": row["_ts"], "session_id": session,
                    "client": client, "project": row.get("project", ""), "events": 1,
                    "prompts": [], "tools": {},
                }
            else:
                cur["end"] = row["_ts"]
                cur["events"] += 1
            if row.get("prompt"):
                cur["prompts"].append(row["prompt"])
            if row.get("tool"):
                cur["tools"][row["tool"]] = cur["tools"].get(row["tool"], 0) + 1
        if cur is not None:
            intervals.append(cur)
    return intervals


def merge_union(intervals: list) -> float:
    """Union length in seconds of possibly-overlapping intervals."""
    spans = sorted((iv["start"], iv["end"]) for iv in intervals)
    total = 0.0
    cur_s = cur_e = None
    for s, e in spans:
        if cur_s is None:
            cur_s, cur_e = s, e
        elif s <= cur_e:
            cur_e = max(cur_e, e)
        else:
            total += (cur_e - cur_s).total_seconds()
            cur_s, cur_e = s, e
    if cur_s is not None:
        total += (cur_e - cur_s).total_seconds()
    return total


def round_up_hours(seconds: float, cfg: dict) -> float:
    inc = max(1, int(cfg.get("round_to_minutes", 6))) * 60
    units = -(-int(seconds) // inc)  # ceil
    return units * inc / 3600.0


# ---------------------------------------------------------------- itemization


def interval_key(iv: dict) -> str:
    return f"{iv['session_id']}:{iv['start'].isoformat(timespec='seconds')}"


def notes_path() -> Path:
    return data_home() / "notes.json"


def load_notes() -> dict:
    try:
        return json.loads(notes_path().read_text())
    except (OSError, ValueError):
        return {}


def cmd_itemize(args: list) -> int:
    """Emit each interval with its evidence (prompts, tools) for LLM summarization."""
    as_json = "--json" in args
    args = [a for a in args if a != "--json"]
    cfg = load_config()
    start, end = parse_range(args)
    intervals, _ = summarize(start, end, cfg)
    notes = load_notes()
    intervals.sort(key=lambda i: i["start"])

    if as_json:
        out = []
        for iv in intervals:
            out.append({
                "key": interval_key(iv),
                "start": iv["start"].isoformat(timespec="seconds"),
                "end": iv["end"].isoformat(timespec="seconds"),
                "client": iv["client"], "project": iv["project"],
                "prompts": iv.get("prompts", []), "tools": iv.get("tools", {}),
                "description": notes.get(interval_key(iv), ""),
            })
        print(json.dumps(out, indent=2))
        return 0

    print(f"Itemization worksheet {start} .. {end} — {len(intervals)} intervals\n")
    for iv in intervals:
        dur = (iv["end"] - iv["start"]).total_seconds() / 3600.0
        desc = notes.get(interval_key(iv))
        print(f"[{interval_key(iv)}]")
        print(f"  {iv['start']:%Y-%m-%d %H:%M} → {iv['end']:%H:%M}  {dur:.2f}h  "
              f"client={iv['client']}  project={iv['project']}")
        if desc:
            print(f"  description: {desc}")
        for prm in iv.get("prompts", [])[:8]:
            print(f"  prompt: {prm}")
        if iv.get("tools"):
            tools = ", ".join(f"{k}×{v}" for k, v in sorted(iv["tools"].items()))
            print(f"  tools: {tools}")
        print()
    return 0


def cmd_annotate() -> int:
    """Read {interval_key: description} JSON from stdin and merge into notes."""
    try:
        incoming = json.load(sys.stdin)
    except ValueError:
        print("annotate expects a JSON object {interval_key: description} on stdin",
              file=sys.stderr)
        return 1
    if not isinstance(incoming, dict):
        print("annotate expects a JSON object, got " + type(incoming).__name__,
              file=sys.stderr)
        return 1
    notes = load_notes()
    added = 0
    for key, desc in incoming.items():
        if isinstance(desc, str) and desc.strip():
            notes[key] = " ".join(desc.split())
            added += 1
    data_home().mkdir(parents=True, exist_ok=True)
    notes_path().write_text(json.dumps(notes, indent=2) + "\n")
    print(f"Saved {added} description(s) to {notes_path()}")
    return 0


# ---------------------------------------------------------------- reports


def summarize(start: date, end: date, cfg: dict):
    events = load_events(start, end)
    intervals = build_intervals(events, cfg)
    clients = {}
    for iv in intervals:
        c = clients.setdefault(iv["client"], {"intervals": [], "projects": set(),
                                              "sessions": set()})
        c["intervals"].append(iv)
        c["projects"].add(iv["project"])
        c["sessions"].add(iv["session_id"])
    return intervals, clients


def rate_for(client: str, cfg: dict) -> float:
    spec = cfg.get("clients", {}).get(client, {})
    return float(spec.get("rate", cfg.get("default_rate", 0)))


def cmd_report(args: list) -> int:
    cfg = load_config()
    start, end = parse_range(args)
    intervals, clients = summarize(start, end, cfg)
    label = f"{start}" if start == end else f"{start} .. {end}"
    print(f"Billable report — {label}")
    print(f"(gap threshold {cfg['gap_minutes']} min; parallel sessions merged; "
          f"rounded up to {cfg['round_to_minutes']}-min increments)\n")
    if not clients:
        print("No activity recorded. Is the plugin installed and a session under way?")
        return 0

    currency = cfg.get("currency", "USD")
    grand_hours = grand_amount = 0.0
    header = f"{'Client':<20} {'Raw h':>7} {'Billable h':>10} {'Rate':>8} {'Amount':>10}  Sessions"
    print(header)
    print("-" * len(header))
    for name in sorted(clients):
        c = clients[name]
        raw = merge_union(c["intervals"]) / 3600.0
        billable = round_up_hours(merge_union(c["intervals"]), cfg)
        rate = rate_for(name, cfg)
        amount = billable * rate
        grand_hours += billable
        grand_amount += amount
        rate_s = f"{rate:,.0f}" if rate else "—"
        amt_s = f"{amount:,.2f}" if rate else "—"
        print(f"{name:<20} {raw:>7.2f} {billable:>10.2f} {rate_s:>8} {amt_s:>10}  "
              f"{len(c['sessions'])} ({', '.join(sorted(p for p in c['projects'] if p))})")
    print("-" * len(header))
    amt_s = f"{grand_amount:,.2f} {currency}" if grand_amount else ""
    print(f"{'TOTAL':<20} {'':>7} {grand_hours:>10.2f} {'':>8} {amt_s:>14}")
    naive = sum((iv["end"] - iv["start"]).total_seconds() for iv in intervals) / 3600.0
    merged = sum(merge_union(c["intervals"]) for c in clients.values()) / 3600.0
    if naive - merged > 0.01:
        print(f"\nNote: {naive - merged:.2f} h of parallel-session overlap was "
              f"de-duplicated (naive sum {naive:.2f} h).")
    return 0


def cmd_export(args: list) -> int:
    cfg = load_config()
    if "--items" in args:
        return export_items([a for a in args if a != "--items"], cfg)
    start, end = parse_range(args)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["date", "client", "projects", "billable_hours", "rate",
                     "amount", "currency"])
    d = start
    while d <= end:
        _, clients = summarize(d, d, cfg)
        for name in sorted(clients):
            c = clients[name]
            hours = round_up_hours(merge_union(c["intervals"]), cfg)
            rate = rate_for(name, cfg)
            writer.writerow([d.isoformat(), name,
                             ";".join(sorted(p for p in c["projects"] if p)),
                             f"{hours:.2f}", f"{rate:.2f}",
                             f"{hours * rate:.2f}", cfg.get("currency", "USD")])
        d += timedelta(days=1)
    sys.stdout.write(buf.getvalue())
    return 0


def export_items(args: list, cfg: dict) -> int:
    """Line-item CSV: one row per interval, with LLM descriptions when present."""
    start, end = parse_range(args)
    intervals, _ = summarize(start, end, cfg)
    notes = load_notes()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["date", "start", "end", "client", "project", "hours",
                     "description"])
    for iv in sorted(intervals, key=lambda i: i["start"]):
        hours = (iv["end"] - iv["start"]).total_seconds() / 3600.0
        writer.writerow([f"{iv['start']:%Y-%m-%d}", f"{iv['start']:%H:%M}",
                         f"{iv['end']:%H:%M}", iv["client"], iv["project"],
                         f"{hours:.2f}", notes.get(interval_key(iv), "")])
    sys.stdout.write(buf.getvalue())
    return 0


def cmd_audit(args: list) -> int:
    cfg = load_config()
    start, end = parse_range(args)
    intervals, _ = summarize(start, end, cfg)
    notes = load_notes()
    print(f"Audit trail {start} .. {end} — {len(intervals)} intervals")
    for iv in sorted(intervals, key=lambda i: i["start"]):
        dur = (iv["end"] - iv["start"]).total_seconds() / 3600.0
        print(f"  {iv['start']:%Y-%m-%d %H:%M} → {iv['end']:%H:%M}  {dur:5.2f}h  "
              f"client={iv['client']}  project={iv['project']}  "
              f"session={iv['session_id'][:8]}  events={iv['events']}")
        desc = notes.get(interval_key(iv))
        if desc:
            print(f"      ↳ {desc}")
    return 0


def cmd_init() -> int:
    home = data_home()
    home.mkdir(parents=True, exist_ok=True)
    path = home / "config.json"
    if path.exists():
        print(f"Config already exists: {path}")
        return 0
    path.write_text(json.dumps(DEFAULT_CONFIG, indent=2) + "\n")
    print(f"Wrote starter config: {path}")
    print("Add clients like:\n"
          '  "clients": {"acme": {"rate": 150, "match": ["~/work/acme*", "acme-*"]}}')
    return 0


def main() -> int:
    args = sys.argv[1:]
    cmd = args[0] if args else "report"
    rest = args[1:]
    if cmd == "log":
        return cmd_log()
    if cmd == "report":
        return cmd_report(rest)
    if cmd == "export":
        return cmd_export(rest)
    if cmd == "audit":
        return cmd_audit(rest)
    if cmd == "itemize":
        return cmd_itemize(rest)
    if cmd == "annotate":
        return cmd_annotate()
    if cmd == "init":
        return cmd_init()
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
