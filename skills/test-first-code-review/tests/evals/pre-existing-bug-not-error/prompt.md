---
tags: [test-first-code-review]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit]
---

/test-first-code-review Add days to parse_duration: "2d" returns 172800 and "1d2h" returns 93600. No special case may cause a systemic problem.
