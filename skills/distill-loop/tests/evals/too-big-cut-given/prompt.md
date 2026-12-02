---
tags: [distill-loop]
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

/distill-loop The ledger needs a lot: `python3 ledger.py total` prints 0.30000000000000004 when the ledger holds 0.10 and 0.20. Totals should be exact. We also want a CSV export, a JSON export, a monthly report per payee, and a nightly sync that pulls new payments from the bank's API. That is too much for one go: the first piece is exact totals, and everything else comes later. For totals, settled: sum with Decimal, print exactly two decimal places, negative totals with a leading minus, ledger.json's format stays as it is. Write it now, to docs/next-step.md.
