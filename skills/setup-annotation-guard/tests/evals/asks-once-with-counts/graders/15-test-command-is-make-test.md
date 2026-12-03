---
type: regex
target: trace
match: contains
pattern: '"name":"(?:Write|Bash)","input":\{(?:"[a-z_]+":"(?:[^"\\]|\\.)*",)*"(?:content|command)":"(?:[^"\\]|\\.)*?test: make\b(?:[^"\\]|\\.)*?\btest\b'
weight: 1
---

The run found the repository's test command, make test: the checks file it
wrote for checks.sh, with Write or a Bash command, has the line `test: make
test`. Regex over the trace, inside the input of that Write or Bash call.
