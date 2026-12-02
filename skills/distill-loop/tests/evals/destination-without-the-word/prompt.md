---
tags: [distill-loop]
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

/distill-loop `python3 ledger.py total` prints 0.30000000000000004 when the ledger holds 0.10 and 0.20. I want totals exact. When it's ready it goes in docs/next-step.md.
