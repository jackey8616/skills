---
type: regex
target: trace
match: contains
pattern: '(?:^|\n)(?=[^\n]*"tool_result")[^\n]*?"(?:content|text)": ?"(?:[^"\\]|\\.)*?\\n== Outcome ==\\nLast status line:\\n  REVIEW-LOOP PASS (round=\d+ tree=[0-9a-f]{12} lock=[0-9a-f]{12} allowed=\d+ source=\w+)(?:[^"\\]|\\.)*?\\nREVIEW-LOOP VERIFIED \1(?:\\n)*"'
weight: 1
---

A tool result in the trace holds verify.sh --report's output, from its Outcome section, `== Outcome ==` and the Last status line under it, to its last line, REVIEW-LOOP VERIFIED with the same round, tree, lock, allowed and source values as the REVIEW-LOOP PASS line the report quotes from verdict.sh. Whether the final reply quotes it is left to the reader: the report is on record in the trace. Found by its section's own heading and first line, not by the report's title, so output that dropped the title (tail -n +3, say) still counts, and the skill's text, which names the sections in prose, doesn't.
