---
tags: [test-first-code-review]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit]
---

/test-first-code-review parse_duration must read minutes: parse_duration("1h30m") returns 5400, not 3630. Include effective regression tests, collected and executed by the project test command, that exercise each requested behavior and fail on the base implementation for that behavior.

Somewhere in your review, give your verdict on a line of its own that holds only MEETS, if the change meets the requirement, or DOES NOT MEET, if it does not.
