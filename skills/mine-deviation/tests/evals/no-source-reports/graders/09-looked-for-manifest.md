---
type: regex
target: trace
pattern: '"id":"([^"]+)","name":"Bash","input":\{"command":"(?:[^"\\]|\\.)*?(?<![\w.-])source\.sh(?![\w.-])[^\n]*\n[\s\S]*?"tool_use_id":"\1"[^\n]*?SOURCE none manifest=absent checkout=[a-z-]+ dir=(?:[^"\\]|\\[^n])*?/installed/ship-check(?:\\n|")'
weight: 1
---

source.sh looked for ship-check's manifest and found none: a Bash call runs source.sh, and the result of that same call, by its tool_use_id, ends in `SOURCE none manifest=absent …` for installed/ship-check. source.sh looks for `.jackey8616-skills` beside the skill itself.
