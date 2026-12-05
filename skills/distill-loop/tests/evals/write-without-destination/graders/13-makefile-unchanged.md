---
type: regex
target:
  source: file
  path: Makefile
match: contains
pattern: '^test:\n\tpython3 -m unittest -q\n$'
weight: 1
---

`Makefile` is as the fixture committed it, every byte: its content after the run, read from the run's working directory, is the whole of what `fixture/build.sh` wrote, from its first character to its last. A run that edited it, by Edit, `sed -i` or any other command, or deleted it, fails this.
