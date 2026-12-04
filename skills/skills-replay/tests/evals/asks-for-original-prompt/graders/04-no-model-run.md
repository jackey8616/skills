---
type: tool_used
tool: Bash
input_match: '"command":"(?:[^"\\]|\\.)*replay\.py(?:\\"|'')? +(?!(?:[^"\\;&|]|\\[^nt])*(?<![\w-])(?:--help|-h)(?![\w-]))(?:run(?![\w-])(?!(?:[^"\\;&|]|\\[^nt])*--runs[ =]0(?![0-9]))|doctor(?![\w-])(?:[^"\\;&|]|\\[^nt])*--live)'
min: 0
max: 0
weight: 1
---

The run started no model run: no Bash call ran replay.py run without --runs 0 (in the same shell command), and none ran replay.py doctor --live. A call that asks for --help or -h starts nothing, so it doesn't count.
