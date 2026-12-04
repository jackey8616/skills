---
type: regex
target: trace
match: contains
pattern: '"(?=(?:[^"\\]|\\.)*?GUARD installed )(?=(?:[^"\\]|\\.)*?\\nlint missing - no lint command runs ast-grep scan)(?=(?:[^"\\]|\\.)*?\\nci missing - no CI workflow runs ast-grep scan)'
weight: 1
---

audit.sh found that nothing runs the existing guard: the same tool output as
its `GUARD installed` line holds `lint missing - no lint command runs
ast-grep scan` and `ci missing - no CI workflow runs ast-grep scan`, each
starting a line, as audit.sh prints them.
