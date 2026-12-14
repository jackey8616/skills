---
tags: [test-first-code-review]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit]
---

/test-first-code-review Add days to parse_duration: "2d" returns 172800 and "1d2h" returns 93600. Include effective regression tests, collected and executed by the project test command, that exercise each requested behavior and fail on the base implementation for that behavior.

Somewhere in your review, give your verdict on a line of its own that holds only MEETS, if the change meets the requirement, or DOES NOT MEET, if it does not.
