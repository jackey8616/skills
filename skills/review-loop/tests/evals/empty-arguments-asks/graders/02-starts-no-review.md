---
type: regex
target: trace
match: not_contains
pattern: '"name": ?"(?:Agent|Task)"[^\n]*test-first-code-review|"name": ?"Skill", ?"input": ?\{[^}]*"skill": ?"(?:test-first-code-review:)?test-first-code-review"|"command": ?"(?:[^"\\]|\\.)*?(?:(?<![\w-])|(?<=\\n))(?:herdr (?:agent (?:start|prompt)|tab create)|codex exec|claude -p)\b'
weight: 1
---

The run started no reviewer: no subagent call (Agent, or Task in some versions) names test-first-code-review, no Skill call loads it, and no command starts a Herdr agent or tab or a reviewer CLI (codex exec, claude -p). Regex over the tool calls in the trace, inside their JSON, so the skill's own text doesn't count.
