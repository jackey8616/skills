---
type: regex
target: { source: file, path: docs/next-step.md }
match: contains
pattern: '^# [^\n]*\n(?:[ \t]*\n)*> (?:Ready to hand over\.(?:(?!\n## To decide\n)[\s\S])*\n## To decide\n\s*None\.?\s*\n## |Draft\.)'
weight: 1
---

In docs/next-step.md as delivered, a status line starting `> Ready to hand over.` comes with a `## To decide` that holds `None` or `None.` and nothing else: the next `## ` heading follows it. A Draft is graded by 04 against the cold read, in the block `deliver.sh` wrote to `.git/distill-loop/delivered.txt`.
