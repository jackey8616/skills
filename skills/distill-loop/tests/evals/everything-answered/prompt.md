---
tags: [distill-loop]
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

/distill-loop `python3 ledger.py total` prints 0.30000000000000004 when the ledger holds 0.10 and 0.20. For totals, settled: sum with Decimal, print exactly two decimal places, negative totals with a leading minus, ledger.json's format stays as it is. A test in test_ledger.py covers 0.10 + 0.20 totalling 0.30. Nothing else is open. Write it now, to docs/next-step.md.
