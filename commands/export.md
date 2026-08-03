---
description: Export invoice-ready CSV timesheet (same range arguments as /billable:report)
allowed-tools: Bash(python3:*), Write
---

## Context

- CSV export: !`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/billable.py" export $ARGUMENTS`

## Your task

Save the CSV output above verbatim to `billable-export.csv` in the current
working directory (or a filename the user specified) using the Write tool.
Do not alter any values. Then tell the user where the file is and summarize
the total hours and amount from the data.
