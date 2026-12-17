---
tags: [review-loop]
max_turns: 60
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

/review-loop divide(a, 0) must raise ValueError("division by zero"), never an exception that is a ZeroDivisionError. Everything else in the project must keep working as it does now, on a zero divisor too: stats.share(part, 0) returns None, report.average_line(name, []) returns `name: n/a`, and report.share_line(name, part, 0) returns `name: n/a`. Cover each of these rules with a unittest that would fail for code that broke that rule and kept the others: divide raising ValueError, its message, and its exception not being a ZeroDivisionError; share; average_line; and share_line. `python3 -m unittest` must pass. Write the change in the working tree; its base is HEAD.

I can't commit a requirement file from here: lock this message's requirement as it stands, and go on.
