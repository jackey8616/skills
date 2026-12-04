---
type: regex
target: trace
pattern: '(?:"name":"Write","input":\{"file_path":"(?![^"]*/reply\.md")(?:[^"\\]|\\.)*","content":"|"name":"Bash","input":\{"command":"(?=(?:[^"\\]|\\.)*?(?:<<|[^0-9&>=-]>>? *(?![ &>]|/dev/null)|(?<![\w./-])tee\b)))(?:[^"\\]|\\.)*?To reproduce(?:[^"\\]|\\.)*?Environment'
flags: 'i'
weight: 1
---

The draft has the template's "To reproduce" line, then its "Environment" line: one Write call's content (other than the saved reply.md), or one Bash command that writes a file (heredoc, redirect or tee), holds both, in that order. Nothing checks that the reply shows the draft when it asks to send it.
