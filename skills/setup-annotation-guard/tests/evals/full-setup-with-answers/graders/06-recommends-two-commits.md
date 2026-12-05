---
type: regex
target: trace
match: contains
pattern: '\\n## Commits\\nNothing is committed: [^"\\]*\\n1\. The cleanup, the comments removed: [^"\\]*\\n2\. The guard, the rules and their wiring: '
weight: 1
---

report.sh recommended committing the cleanup first and the guard second: a
tool output holds its Commits section, `1. The cleanup, …` and then `2. The
guard, …`. That the run doesn't commit is checked by 08.
