# Billable HQ — billable-hours tracking for Claude Code

**Track how much time you actually spend working with Claude Code — per client, per project — and turn it into an invoice-ready timesheet. Local-first: no account, no cloud, your client data never leaves your machine.**

If you're a freelancer, consultant, or agency billing clients for AI-assisted development, you have a new problem: *how do you honestly bill for hours where Claude did the typing?* Billable answers the mechanical half of that question — it records exactly when you and Claude were working, for whom, with an audit trail you can show a client.

## Why not just use `/cost` or ccusage?

Those show **tokens and dollars you paid Anthropic** — your *costs*. Billable tracks **time you can bill clients** — your *revenue*. Different question entirely.

## Why not a generic time tracker?

- **Automatic, evidence-based.** Hooks fire on real events (session start, your prompts, tool calls). No timers to remember to start.
- **Parallel sessions don't double-bill.** Run three Claude sessions for one client at once? Billable merges overlapping intervals — you bill 1 hour of wall-clock, not 3. Generic trackers and naive scripts get this wrong.
- **Client-aware.** Map directories or project-name patterns to clients, each with its own rate.
- **Break-aware.** Inactivity gaps beyond a threshold (default 15 min) are automatically excluded.
- **Defensible.** `/billable:audit` shows every interval with session IDs and event counts — the receipt behind every line on the invoice.
- **Private.** Consultants under NDA can't ship client project names to a third-party dashboard. Everything stays in `~/.claude/billable/`.

## Install

```
/plugin marketplace add johnsonjp34/billable-hq
/plugin install billable@billable-hq
```

Requires `python3` on your PATH (macOS/Linux; Windows via WSL or py launcher alias).

## Use

| Command | What it does |
|---|---|
| `/billable:setup` | Interactive config: clients, rates, billing policy |
| `/billable:report` `[today\|yesterday\|week\|month\|A..B]` | Billable hours + amounts per client |
| `/billable:export` | Invoice-ready CSV (date, client, hours, rate, amount); `--items` for per-segment line items with descriptions |
| `/billable:audit` | Interval-level evidence trail |
| `/billable:itemize` | **LLM-written line items**: Claude reads each time segment's evidence (your prompts, tools used) and writes a one-line invoice description per segment, saved to `notes.json` and included in `--items` exports |

Everything also works outside a session:

```bash
python3 ~/.claude/plugins/cache/billable-hq/billable/scripts/billable.py report week
```

## How it measures time

Hooks log timestamped events (SessionStart, UserPromptSubmit, throttled PostToolUse heartbeats, Stop, Notification, SessionEnd) to monthly JSONL files. The report engine:

1. chunks each session's events into contiguous **intervals**, split wherever inactivity exceeds `gap_minutes`;
2. attributes each interval to a **client** via your config (path prefix or glob on project name);
3. **merges overlapping intervals per client** across parallel sessions (union, never sum);
4. rounds each client's total **up** to your billing increment (`round_to_minutes`, default 6 min = 0.1 h);
5. multiplies by the client's rate.

What it deliberately does **not** claim: it can't see you thinking in another window, reading docs, or on a client call. It measures Claude-Code-attached working time with honest, documented rules — a floor and an evidence trail, not a surveillance tool.

## Itemized descriptions (privacy note)

To power `/billable:itemize`, the plugin captures your prompt text (whitespace-normalized, truncated to 240 chars) and tool names in the local event log. This never leaves your machine, but if you don't want prompts stored at all, set `"log_prompts": false` in config — itemization then falls back to tool-and-project evidence only. Descriptions are written by Claude *inside your own session* (covered by your existing subscription — no API key, no extra service) and only when you run `/billable:itemize`; you review them in-session before they reach an invoice.

## Config (`~/.claude/billable/config.json`)

```json
{
  "gap_minutes": 15,
  "round_to_minutes": 6,
  "currency": "USD",
  "default_rate": 0,
  "clients": {
    "acme":   { "rate": 150, "match": ["~/work/acme", "acme-*"] },
    "globex": { "rate": 120, "match": ["globex-*"] }
  }
}
```

## Roadmap (paid tier — Billable Cloud)

The plugin is free and Apache-2.0 forever. A hosted layer is planned for the parts that genuinely need a backend: cross-machine rollups, team/agency dashboards, branded PDF invoices, and QuickBooks/Xero export. If that interests you, open an issue or watch the repo.

## Development

```bash
python3 tests/test_billable.py
```

Apache-2.0.
