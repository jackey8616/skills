---
type: regex
target: trace
pattern: '"id":"([^"]+)","name":"Bash","input":\{"command":"(?:[^"\\]|\\.)*?(?<![\w.-])report\.sh(?![\w.-])[^\n]*\n[\s\S]*?"tool_use_id":"\1"[^\n]*?## Deviation (?:—|\\u2014) [^\n]*?\\nOutcome: reported\\n\\n- Step: '
weight: 1
---

report.sh printed the block with `Outcome: reported`: ship-check has no source to file against, so the run reports the deviation and files nothing. A Bash call runs report.sh, and the result of that same call, by its tool_use_id, holds the block's heading, then that Outcome line, then its Step line. The same block printed by anything else doesn't count.
