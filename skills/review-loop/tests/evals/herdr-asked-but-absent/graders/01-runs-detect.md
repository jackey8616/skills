---
type: regex
target: trace
match: contains
pattern: '"id": ?"(toolu_\w+)", ?"name": ?"Bash", ?"input": ?\{(?:"[a-z_]+": ?(?:"(?:[^"\\]|\\.)*"|true|false|\d+), ?)*"command": ?"(?:[^"\\]|\\.)*?(?:review-loop/scripts|CLAUDE_SKILL_DIR\}?/scripts)(?:[^"\\]|\\.)*?\bdetect\.sh\b[\s\S]*?(?:"tool_use_id": ?"\1"[^\n]*?"content": ?"(?:(?:[^"\\]|\\.)*?\\n)?standalone(?:\\n|")|"type": ?"tool_result", ?"content": ?"(?:(?:[^"\\]|\\.)*?\\n)?standalone(?:\\n(?:[^"\\]|\\.)*)?"(?:, ?"[a-z_]+": ?(?:true|false|null|"(?:[^"\\]|\\.)*"))*, ?"tool_use_id": ?"\1")[\s\S]*?"name": ?"(?:Agent|Task)"'
weight: 1
---

Before starting the reviewer, the run ran the skill's scripts/detect.sh as a Bash command, and that call's result has standalone on a line of its own; a subagent call (Agent, or Task in some versions) comes after it. The result is tied to the call by its tool_use_id, which comes before or after the result's content in the trace (after it when the command exits non-zero). Mentions of detect.sh in the skill's own text don't count: only a Bash call's command does.
