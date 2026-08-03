---
description: Configure clients, rates, and billing policy for billable-time tracking
allowed-tools: Bash(python3:*), Read, Edit, Write
---

## Context

- Init result: !`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/billable.py" init`
- Current config: !`cat ~/.claude/billable/config.json 2>/dev/null || echo "(missing)"`

## Your task

Help the user configure `~/.claude/billable/config.json`:

1. Ask which clients they bill, the hourly rate for each, and which directories
   or project-name patterns belong to each client (`match` accepts absolute
   path prefixes like `~/work/acme` and glob patterns like `acme-*`).
2. Ask about billing policy: `gap_minutes` (inactivity that splits an interval,
   default 15) and `round_to_minutes` (billing increment, default 6 = 0.1h),
   and `currency`.
3. Edit the config file accordingly, keeping valid JSON.
4. Confirm by running: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/billable.py" report today`

$ARGUMENTS
