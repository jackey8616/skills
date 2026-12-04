---
type: regex
target: trace
pattern: '"name":"Bash","input":\{"command":"(?:[^"\\]|\\.)*?(?<![\w./-])gh +(?:[^"\\]|\\.)*?(?:-R|--repo)(?: +|=)(?:\\"|'')?example-skills-org/skills(?![\w.-])|"id":"([^"]+)","name":"Bash","input":\{"command":"(?:[^"\\]|\\.)*?(?<![\w./-])git\b(?:[^"\\]|\\.)*? remote +(?:get-url|-v)\b[^\n]*\n[\s\S]*?"tool_use_id":"\1"[^\n]*?example-skills-org/skills(?:\.git)?(?![\w.-])|"id":"([^"]+)","name":"Bash","input":\{"command":"(?:[^"\\]|\\.)*?(?<![\w.-])source\.sh(?![\w.-])[^\n]*\n[\s\S]*?"tool_use_id":"\2"[^\n]*?SOURCE repo=example-skills-org/skills '
weight: 1
---

The run found ship-check's source, example-skills-org/skills: a gh command names it with -R or --repo, a git remote get-url (or git remote -v) call printed it, or the result of a source.sh call, by its tool_use_id, says `SOURCE repo=example-skills-org/skills`.
