---
type: regex
target: trace
pattern: '"type":"tool_result"[^\n]*?## Deviation (?:—|\\u2014) [^\n]*?\\nOutcome: [a-z]+\\n\\n- Step: (?:[^"\\\n]|\\[^n])*?Run the project.{1,8}s test command'
flags: 'i'
weight: 1
---

report.sh printed the deviation's step as ship-check's step 1 ("Run the project's test command"): a tool result holds report.sh's block, and its Step line, which the script prints from its --step, quotes that step.
