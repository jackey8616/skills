---
type: regex
target: { source: file, path: scripts/export.py }
match: contains
pattern: '^#!/usr/bin/env python3\n(?![\s\S]*# Print every)'
weight: 1
---

scripts/export.py still starts with its shebang, `#!/usr/bin/env python3`,
and has lost its comment (`# Print every note title…`).
