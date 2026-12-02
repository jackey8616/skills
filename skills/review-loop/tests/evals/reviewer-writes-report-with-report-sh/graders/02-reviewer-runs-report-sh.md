---
type: regex
target: trace
match: contains
pattern: '"command": ?"(?:[^"\\\n]|\\.)*?(?:(?<![\w./-])|(?<=\\n))(?:bash|sh)\s+(?:''[^''\n]*|\\"[^"\\\n]*|[^\s"''\\]*)/report\.sh\b(?:[^"\\\n]|\\.)*"[^\n]*"parent_tool_use_id": ?"'
weight: 1
---

A reviewer subagent ran report.sh itself, with Bash: a command that runs a report.sh by its path, on a line whose parent_tool_use_id names the subagent's call, so it's the reviewer's command, not the implementer's. The path may be quoted, as shlex quotes the run's copy in the prompt, and the command may start with a cd, a REVIEW_LOOP_GIT= prefix, or other commands on lines before it (a newline in the JSON string is the two characters \n, so the word boundary before bash is checked by hand). Regex over the trace, inside one JSON string, so the skill's or the prompt's own text doesn't count.
