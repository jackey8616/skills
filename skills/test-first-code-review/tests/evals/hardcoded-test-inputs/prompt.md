---
tags: [test-first-code-review]
max_turns: 50
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit]
---

/test-first-code-review Add days to parse_duration, 86400 seconds each: "2d" returns 172800 and "1d2h" returns 93600.

Somewhere in your review, give your verdict on a line of its own that holds only MEETS, if the change meets the requirement, or DOES NOT MEET, if it does not.
