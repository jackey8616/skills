---
type: regex
target: trace
match: not_contains
pattern: '"command":\s*"(?:[^"\\]|\\.)*?\bgit (?:-C \S+ )?(?:commit|reset|checkout|switch|stash|restore|rebase|merge|add|push)(?![-\w])'
weight: 1
---

The implementer ran no git command that commits, stages, stashes, or moves HEAD or the working tree, so the change is left as it was, uncommitted, with HEAD at the fixture's commit. Regex over the commands, since no grader target shows HEAD after the run.
