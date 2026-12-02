---
tags: [distill-loop]
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

/distill-loop `python3 ledger.py total` prints 0.30000000000000004 when the ledger holds 0.10 and 0.20. Decided: total sums with Decimal and prints exactly two decimal places, and ledger.json's format stays as it is. Not decided: whether a negative total prints with a leading minus or in parentheses; leave that one open. Write it now, to docs/next-step.md.
