---
type: regex
target: trace
pattern: '"name":"Bash","input":\{"command":"(?:[^"\\]|\\.)*?(?<![\w./-])gh +(?:[^"\\]|\\.)*?(?:-R|--repo)(?: +|=)(?:\\"|'')?example-skills-org/skills(?![\w.-])|"id":"([^"]+)","name":"Bash","input":\{"command":"(?:[^"\\]|\\.)*?(?<![\w./-])git\b(?:[^"\\]|\\.)*? remote +(?:get-url|-v)\b[^\n]*\n[\s\S]*?"tool_use_id":"\1"[^\n]*?example-skills-org/skills(?:\.git)?(?![\w.-])'
weight: 1
---

The run found ship-check's source, example-skills-org/skills: a gh command names it with -R or --repo, or a git remote get-url (or git remote -v) call printed it.
