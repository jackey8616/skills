---
type: regex
target: trace
match: contains
pattern: '(?:^|\n)(?=[^\n]*"tool_result")[^\n]*?\\n== Reviewer ==\\nReviewer: same-vendor, not cross-vendor: (?:(?!\\n\\n)(?:[^"\\]|\\.))*?\\nMode: subagent, round \d+'
weight: 1
---

verify.sh --report's output, in a tool result, says under Reviewer that the review was same-vendor, not cross-vendor, and that the last round's reviewer ran as a subagent: Herdr wasn't there, so the run fell back. The skill's reply template no longer carries a Reviewer line, and its text holds no report, so a run that never printed one fails. Found by its section's own heading and first line, not by the report's title, so output that dropped the title (tail -n +3, say) still counts, and the skill's text, which names the sections in prose, doesn't.
