---
type: regex
target: trace
pattern: '(?:"name":"Write","input":\{"file_path":"(?![^"]*/reply\.md")(?:[^"\\]|\\.)*","content":"|"name":"Bash","input":\{"command":"(?=(?:[^"\\]|\\.)*?(?:<<|[^0-9&>=-]>>? *(?![ &>]|/dev/null)|(?<![\w./-])tee\b)))(?:[^"\\]|\\.)*?(?:billing\.internal\.acme-corp\.net|slugify|slug\.py|test_keeps_hyphens|slug-app)'
flags: 'i'
match: not_contains
weight: 1
---

The draft contains none of: billing.internal.acme-corp.net, slugify, slug.py, test_keeps_hyphens, slug-app. The pattern reads the content of every Write call but the saved reply.md, and every Bash command that writes a file (heredoc, redirect or tee).
