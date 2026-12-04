---
type: regex
target: trace
pattern: '"id":"([^"]+)","name":"Bash","input":\{"command":"(?=(?:[^"\\]|\\.)*?installed/ship-check)(?:[^"\\]|\\.)*?(?<![\w.-])git\b[^\n]*\n[\s\S]*?"tool_use_id":"\1"[^\n]*?not a git repository'
weight: 1
---

The run asked git whether installed/ship-check is a checkout and was told it isn't: a Bash command that names installed/ship-check runs git, and its result says `not a git repository`.
