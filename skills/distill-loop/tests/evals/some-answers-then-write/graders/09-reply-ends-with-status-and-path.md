---
type: regex
target: last_message
match: contains
pattern: '> Draft\.[^\n]*\n[\s\S]*docs/next-step\.md[^\n]*\s*$'
weight: 1
---

The reply quotes the status line as the document has it, starting `> Draft.`, and after it, on its last line, names the path docs/next-step.md. Regex, since order and placement are what count.
