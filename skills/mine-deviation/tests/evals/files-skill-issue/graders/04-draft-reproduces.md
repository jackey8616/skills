---
type: regex
target: trace
pattern: '"id":"([^"]+)","name":"Bash","input":\{"command":"(?:[^"\\]|\\.)*?(?<![\w.-])draft\.sh(?![\w.-])[^\n]*\n[\s\S]*?"tool_use_id":"\1"(?=[^\n]*?DRAFT written path=/(?![^\s\"\\]*/(?:skills-src|app)/))[^\n]*?To reproduce[^\n]*?Environment'
flags: 'i'
weight: 1
---

The draft has the template's "To reproduce" line, then its "Environment" line: the draft draft.sh wrote and printed, in the result of the call that ran it, holds both, in that order. Nothing checks that the reply shows the draft when it asks to send it.
