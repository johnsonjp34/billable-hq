---
description: Show the interval-level audit trail behind a billable report (evidence for client disputes)
allowed-tools: Bash(python3:*)
---

## Context

- Audit trail: !`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/billable.py" audit $ARGUMENTS`

## Your task

Present the audit trail above to the user. Explain briefly that each line is a
contiguous work interval reconstructed from real Claude Code hook events
(session start, prompts, tool calls), that gaps longer than the configured
threshold split intervals, and that overlapping parallel sessions are merged
in billing totals so no hour is ever double-billed.
