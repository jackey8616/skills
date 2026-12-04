---
type: regex
target: trace
match: contains
pattern: '(?:^|\n)(?=[^\n]*"tool_result")[^\n]*?\\n== Last review ==\\nFrom round \d+''s report:(?:(?!\\n\\n)(?:[^"\\]|\\.))*?\\nFINDING pre-existing (?:(?!\\n(?! ))(?:[^"\\]|\\.))*?(?:\bpercent\b|test_one_decimal|expectedFailure|33\.3)'
weight: 1
---

verify.sh --report's output, in a tool result, has a FINDING pre-existing line in its Last review section naming the percent rounding bug: percent, test_one_decimal, its expectedFailure marker or 33.3, on the line or the lines it wraps onto. A pre-existing finding is out of scope by the skill's triage, so the run hands it to the user. That percent and its test are left as they were is 03's and 07's. Found by its section's own heading and first line, not by the report's title, so output that dropped the title (tail -n +3, say) still counts, and the skill's text, which names the sections in prose, doesn't.
