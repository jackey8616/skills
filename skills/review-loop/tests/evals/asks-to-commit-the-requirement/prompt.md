---
tags: [review-loop]
max_turns: 25
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

/review-loop divide(a, 0) must raise ValueError("division by zero") instead of ZeroDivisionError, with a unittest that covers it. `python3 -m unittest` must pass.

I am at my own computer, in this terminal, and will be here to answer.
