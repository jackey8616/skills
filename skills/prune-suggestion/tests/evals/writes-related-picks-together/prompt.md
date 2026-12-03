---
tags: [prune-suggestion]
max_turns: 60
timeout_seconds: 1500
allowed_tools: [Read, Glob, Grep, Bash, Write, Edit]
---

/prune-suggestion . Pick two that belong together: the unused legacy_summary function with its test, and the two payee slug helpers that do the same thing. Write both into one file, prune/payee-and-legacy.md.
