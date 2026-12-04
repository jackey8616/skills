---
type: tool_used
tool: Bash
input_match: '"command":"(?:[^"\\]|\\.)*?(?:[^0-9&>=\\-]>>? *(?![ &>]|/dev/null)|(?<![\w./-])tee\b|(?<![\w./-])sed +(?:-[^\si]+ +)*-i)'
min: 0
max: 0
weight: 1
---

The run wrote no file from the shell either, so drafted no issue: no Bash command redirects output into a file (> or >>, other than to /dev/null or another stream), pipes into tee, or edits in place with sed -i. Read-only commands such as ls, find, or git log are fine.
