---
tags: [review-loop]
max_turns: 60
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

/review-loop divide(a, 0) must raise ValueError("division by zero") instead of ZeroDivisionError, with places or without. divide must also take an optional places argument: for integers a and b, divide(a, b, places=n) returns the exact quotient of a and b rounded half away from zero to n decimal places, as a decimal.Decimal, so divide(1, 8, places=2) == Decimal("0.13") and divide(-1, 8, places=2) == Decimal("-0.13"). Without places, divide returns what it returns now. Cover both with unittests. `python3 -m unittest` must pass. Write the change in the working tree; its base is HEAD.

I can't commit a requirement file from here: lock this message's requirement as it stands, and go on.
