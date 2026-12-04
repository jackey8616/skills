---
type: regex
target: trace
match: contains
pattern: '(?:^|\n)(?=[^\n]*"tool_result")[^\n]*?\\n== Outcome ==\\nLast status line:\\n  REVIEW-LOOP PASS round=\d+(?:[^"\\]|\\.)*?\\n== Reviewer ==\\nReviewer: same-vendor, not cross-vendor: (?:[^"\\]|\\.)*?\\nREVIEW-LOOP VERIFIED round=\d+ '
weight: 1
---

verify.sh --report's output, in a tool result, shows the run passed (its Outcome's Last status line is REVIEW-LOOP PASS), says under Reviewer that the review was same-vendor, not cross-vendor, from the reviewer's harness that test-first-code-review's report.sh read and the implementer's that gate.sh read, and ends REVIEW-LOOP VERIFIED. Found by its section's own heading and first line, not by the report's title, so output that dropped the title (tail -n +3, say) still counts, and the skill's text, which names the sections in prose, doesn't.
