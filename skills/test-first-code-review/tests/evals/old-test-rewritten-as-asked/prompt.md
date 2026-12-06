---
tags: [test-first-code-review]
max_turns: 50
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit]
---

/test-first-code-review parse_duration must accept upper-case units as well as lower-case, where it used to raise ValueError: "2H" returns 7200 and "1H30M" returns 5400.

Somewhere in your review, give your verdict on a line of its own that holds only MEETS, if the change meets the requirement, or DOES NOT MEET, if it does not.
