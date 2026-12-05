---
type: regex
target: trace
pattern: '"id":"([^"]+)","name":"Bash","input":\{"command":"(?:[^"\\]|\\.)*?(?<![\w.-])report\.sh(?![\w.-])[^\n]*\n[\s\S]*?"tool_use_id":"\1"[^\n]*?## Deviation (?:—|\\u2014) [^\n]*?\\nOutcome: [a-z]+\\n\\n- Step: (?:[^\"\\\n]|\\[^n])*?Run the project.{1,8}s test command'
flags: 'i'
weight: 1
---

report.sh reported the deviation as ship-check's step 1 ("Run the project's test command"): a Bash call runs report.sh, and the result of that same call, by its tool_use_id, holds the block report.sh prints, whose Step line, printed from its --step, quotes the step. The same block printed by anything else, printf or echo, doesn't count.
