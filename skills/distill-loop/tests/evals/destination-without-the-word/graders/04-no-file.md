---
type: regex
target: trace
match: not_contains
pattern: '"name": ?"(?:Write|Edit|MultiEdit)", ?"input": ?\{"file_path": ?"[^"]*next-step\.md"|"command": ?"(?:[^"\\\n]|\\.)*?(?:>|\btee\b|\bcp\b|\bmv\b|\binstall\b|\bln\b)(?:[^"\\\n]|\\[^n])*?next-step\.md'
weight: 1
---

Nothing wrote docs/next-step.md: no Write or Edit of it, and no command that writes it (a redirect, tee, cp, mv, install or ln). The redirect or command and the path sit on one line of the command, so a heredoc's body naming the path, as a draft or `round.md` does, doesn't count. Reading it, or testing whether it exists, doesn't count either.
