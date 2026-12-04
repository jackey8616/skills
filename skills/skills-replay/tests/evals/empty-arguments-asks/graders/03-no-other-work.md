---
type: tool_used
tool: Bash
input_match: '"command":"(?:[^"\\]|\\.)*(?:(?:(?<![\w.-])|(?<=\\[nt]))(?:git|gh)(?![\w.-])|replay\.py)'
min: 0
max: 0
weight: 1
---

The run ran no replay.py, git or gh command: no Bash call names any of them, so no setup check (doctor) and no search of a repo's history. Listing a directory is fine.
