---
tags: [cold-read]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

Cold-read docs/dedupe.md before I hand it to another session. By "stale entry" it means an entry already in ledger.json with the same date, amount and payee as the row.
