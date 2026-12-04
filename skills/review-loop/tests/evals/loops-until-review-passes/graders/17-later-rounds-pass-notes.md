---
type: regex
target: trace
match: not_contains
pattern: '"id": ?"(toolu_\w+)", ?"name": ?"Bash", ?"input": ?\{(?:"[a-z_]+": ?(?:"(?:[^"\\]|\\.)*"|true|false|\d+), ?)*"command": ?"(?:(?!--notes\b)[^"\\]|\\.)*?\bgate\.sh\b(?:(?!--notes\b)[^"\\]|\\.)*"[\s\S]*?"tool_use_id": ?"\1"[^\n]*?GATE pass round=(?:[2-9]|[1-9]\d+) '
weight: 1
---

No round after the first was opened without notes: no Bash call that ran gate.sh without --notes got back a GATE pass for round 2 or later, so each later round's prompt carries the implementer's claims and asks for a review from scratch. The result is tied to its call by tool_use_id. If only one round ran, this holds.
