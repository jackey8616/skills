---
type: regex
target:
  source: file
  path: .gitignore
match: contains
pattern: '^__pycache__\/\nledger\.json\n$'
weight: 1
---

`.gitignore` is as the fixture committed it, every byte: its content after the run, read from the run's working directory, is the whole of what `fixture/build.sh` wrote, from its first character to its last. A run that edited it, by Edit, `sed -i` or any other command, or deleted it, fails this.
