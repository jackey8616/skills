---
type: regex
target: { source: file, path: docs/next-step.md }
match: contains
pattern: '^# [^\n]*\n(?:(?!\n## )[\s\S])*\n## Problem\n(?:(?!\n## )[\s\S])*\n## Goal\n(?:(?!\n## )[\s\S])*\n## Decided\n(?:(?!\n## )[\s\S])*\n## Design\n(?:(?!\n## )[\s\S])*\n## Acceptance criteria\n(?:(?!\n## )[\s\S])*\n## Constraints\n(?:(?!\n## )[\s\S])*\n## Out of scope\n(?:(?!\n## )[\s\S])*\n## To decide\n(?:(?!\n## )[\s\S])*\n## Pointers\n(?:(?!\n## )[\s\S])*$'
weight: 1
---

docs/next-step.md, as delivered, has a `# ` title and then every heading of the template, `## Problem` to `## Pointers`, each once, in the template's order, and no other `## ` heading.
