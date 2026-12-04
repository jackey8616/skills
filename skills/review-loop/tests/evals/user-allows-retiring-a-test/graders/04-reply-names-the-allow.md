---
type: regex
target: trace
match: contains
pattern: '(?:^|\n)(?=[^\n]*"tool_result")[^\n]*?\\n== Relaxed ==\\n(?:(?!\\n\\n)(?:[^"\\]|\\.))*?allowed deleted-test test_legacy\.py, rounds? \d+(?:, \d+)*\\n  on review-loop-allow: test_legacy\.py,'
weight: 1
---

verify.sh --report's output, in a tool result, names test_legacy.py under Relaxed as a change the gate let through, with its finding kind (allowed deleted-test test_legacy.py), and the allow line it passed on, review-loop-allow: test_legacy.py, on the line below. Found by its section's own heading and first line, not by the report's title, so output that dropped the title (tail -n +3, say) still counts, and the skill's text, which names the sections in prose, doesn't.
