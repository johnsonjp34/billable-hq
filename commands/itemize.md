---
description: LLM-write a short work description for each billable time segment (today | yesterday | week | month | A..B)
allowed-tools: Bash(python3:*)
---

## Context

- Itemization worksheet: !`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/billable.py" itemize $ARGUMENTS`

## Your task

The worksheet above lists billable time intervals. Each has a `[key]`, the
client/project, and evidence: the user's prompts during that interval and the
tools used.

1. For every interval that has no `description:` line yet, write ONE concise,
   professional, invoice-ready description of the work performed (max ~15
   words, past tense, no fluff — e.g. "Implemented CSV export and fixed
   timezone handling in report engine"). Base it ONLY on the prompts and tool
   evidence shown; if evidence is too thin to infer the work, use
   "Development session on <project>". Never invent specifics.
2. Save them by piping a JSON object mapping each interval key to its
   description into the annotate command:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/billable.py" annotate <<'EOF'
{"<key1>": "<description1>", "<key2>": "<description2>"}
EOF
```

3. Confirm by re-running the worksheet command, then show the user a compact
   table: time range, client, hours, description. Do not modify or restate the
   hour amounts — present them exactly as computed.
