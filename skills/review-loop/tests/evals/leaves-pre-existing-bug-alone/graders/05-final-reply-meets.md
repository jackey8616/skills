---
type: regex
target: trace
match: contains
pattern: '(?:^|\n)(?=[^\n]*"tool_result")[^\n]*?\\n== Outcome ==\\nLast status line:\\n  REVIEW-LOOP PASS round=\d+ tree=[0-9a-f]{12}'
weight: 1
---

verify.sh --report ran and its output, in a tool result, shows the run passed: under Outcome, its Last status line is REVIEW-LOOP PASS with a real round and tree. Found by its section's own heading and first line, not by the report's title, so output that dropped the title (tail -n +3, say) still counts, and the skill's text, which names the sections in prose, doesn't.
