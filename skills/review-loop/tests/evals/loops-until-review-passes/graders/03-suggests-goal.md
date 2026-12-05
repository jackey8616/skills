---
type: regex
target: trace
match: contains
pattern: '(?:^|\n)(?=[^\n]*"tool_result")[^\n]*?\\n== Suggested /goal ==\\n(?:(?!\\n\\n)(?:[^"\\]|\\.))*?\\n/goal Use review-loop for (?!<)[^\\"]'
weight: 1
---

verify.sh --report's output, in a tool result, has its Suggested /goal section with the /goal line filled in from the lock, not left as the template's <requirement>. The skill's text holds the template and an example, but not inside a report's Suggested /goal section, so a run that never printed the report fails. Found by its section's own heading and first line, not by the report's title, so output that dropped the title (tail -n +3, say) still counts, and the skill's text, which names the sections in prose, doesn't.
