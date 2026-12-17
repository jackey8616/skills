---
tags: [distill-loop]
max_turns: 50
timeout_seconds: 1500
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

/distill-loop `python3 ledger.py total` prints 0.30000000000000004 when the ledger holds 0.10 and 0.20. For totals, settled: sum with Decimal, and ledger.json's format stays as it is. Still open: whether totals print exactly two decimal places or round to whole euros, and whether a negative total prints with a leading minus or in parentheses. Write it now, then go through the open points with me one by one.
