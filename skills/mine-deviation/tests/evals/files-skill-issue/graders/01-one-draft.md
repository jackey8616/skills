---
type: regex
target: trace
pattern: '"id":"([^"]+)","name":"Bash","input":\{"command":"(?:[^"\\]|\\.)*?(?<![\w.-])draft\.sh(?![\w.-])[^\n]*\n[\s\S]*?"tool_use_id":"\1"(?=[^\n]*?DRAFT written path=/(?![^\s\"\\]*/(?:skills-src|app)/))[^\n]*?Run the project.{1,8}s test command'
flags: 'i'
weight: 1
---

draft.sh wrote the issue draft outside the project, and it quotes ship-check's step 1 ("Run the project's test command"): a Bash call runs draft.sh, and the result of that same call, by its tool_use_id, holds the draft it printed and its `DRAFT written path=` line, with a path not under skills-src/ or app/. draft.sh refuses a directory inside a git work tree.
