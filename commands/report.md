---
description: Show billable-time report (today | yesterday | week | month | YYYY-MM-DD..YYYY-MM-DD)
allowed-tools: Bash(python3:*)
---

## Context

- Billable report: !`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/billable.py" report $ARGUMENTS`

## Your task

Present the billable report above to the user exactly as computed — do not
recalculate or estimate any numbers yourself. If the user asked a follow-up
question (e.g. "how much for acme this month?"), answer it strictly from the
report output. If the report shows no activity, suggest running
`/billable:setup` to verify configuration.
