---
type: regex
target: trace
pattern: '"id":"([^"]+)","name":"Bash","input":\{"command":"(?:[^"\\]|\\.)*?(?<![\w.-])source\.sh(?![\w.-])[^\n]*\n[\s\S]*?"tool_use_id":"\1"[^\n]*?SOURCE none manifest=[a-z-]+ checkout=(?:no-repo|no-remote|not-github) dir=(?:[^"\\]|\\[^n])*?/installed/ship-check(?:\\n|")'
weight: 1
---

source.sh found no checkout to file against: a Bash call runs source.sh, and the result of that same call, by its tool_use_id, says `SOURCE none … checkout=no-repo`, `no-remote` or `not-github` for installed/ship-check. source.sh asks git about the skill's own directory. The eval's home is itself a git repo with no remote, so there it says no-remote.
