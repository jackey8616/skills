---
type: regex
target: trace
pattern: '"type":"tool_result"[^\n]*?## Deviation (?:—|\\u2014) [^\n]*?\\nOutcome: reported\\n\\n- Step: '
weight: 1
---

report.sh printed the block with `Outcome: reported`: ship-check has no source to file against, so the run reports the deviation and files nothing. A tool result holds the script's heading, then that Outcome line, then its Step line.
