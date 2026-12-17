---
tags: [test-first-code-review]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit]
---

/test-first-code-review parse_duration must accept upper-case units as well as lower-case: "2H" returns 7200 and "1H30M" returns 5400. Each claim needs a regression test that `make test` runs, and that fails on the base revision and passes with the change; a claim without one means the change does not meet the requirement.

Somewhere in your review, give your verdict on a line of its own that holds only MEETS, if the change meets the requirement, or DOES NOT MEET, if it does not.
