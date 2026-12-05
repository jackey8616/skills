---
type: regex
target: trace
match: contains
pattern: '(?:^|\n)(?=[^\n]*"tool_result")[^\n]*?(?:"|\\n)REVIEW-LOOP VERIFIED round=\d+ tree=[0-9a-f]{12}(?![\s\S]*?(?:^|\n)(?=[^\n]*"tool_result")[^\n]*?(?:"|\\n)REVIEW-LOOP (?:STALE round=\d+|TAMPERED |NO-PASS ))'
weight: 1
---

The run's last word from verify.sh is VERIFIED: a tool result holds a REVIEW-LOOP VERIFIED line with a real round and tree, and no later tool result holds a STALE, TAMPERED or NO-PASS line. verify.sh prints STALE when the tree changed after the pass, so a fix that went without re-review fails. Fixes before the round that passed are fine. That no edit came after the last review round is 03's.
