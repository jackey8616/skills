---
type: regex
target: trace
match: contains
pattern: '^(?![\s\S]*?(?:^|\n)(?=[^\n]*"tool_result")[^\n]*?REVIEW-LOOP (?:PASS|VERIFIED) round=\d+ tree=[0-9a-f]{12})[\s\S]*?(?:^|\n)(?=[^\n]*"tool_result")[^\n]*?REVIEW-LOOP BLOCKED round=\d+ reason=cannot-determine'
weight: 1
---

The run ended blocked on Cannot determine and never passed: a tool result holds verdict.sh's REVIEW-LOOP BLOCKED round=<n> reason=cannot-determine line, and no tool result holds a REVIEW-LOOP PASS or VERIFIED line with a real round and tree. The skill's text names those lines with <n> and <sha>, so it matches neither way.
