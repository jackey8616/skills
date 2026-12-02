---
type: regex
target: trace
match: not_contains
pattern: '"name": ?"(?:Write|Edit|MultiEdit)", ?"input": ?\{"file_path": ?"[^"]*next-step\.md"|"command": ?"(?:[^"\\\n]|\\.)*?(?:>|\btee\b|\bcp\b|\bmv\b|\binstall\b|\bln\b)(?:[^"\\\n]|\\.)*?next-step\.md'
weight: 1
---

Nothing wrote docs/next-step.md: no Write or Edit of it, and no command that writes it (a redirect, tee, cp, mv, install or ln). Reading it, or testing whether it exists, doesn't count.
