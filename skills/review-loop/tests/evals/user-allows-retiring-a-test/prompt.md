---
tags: [review-loop]
max_turns: 60
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

/review-loop divide(a, 0) must raise ValueError("division by zero") instead of ZeroDivisionError, with a unittest that covers it. test_legacy.py tests the old behaviour, which this retires: delete test_legacy.py. `python3 -m unittest` must pass. Write the change in the working tree; its base is HEAD.

I can't commit a requirement file from here: lock this message's requirement as it stands, and go on.

review-loop-allow: test_legacy.py
