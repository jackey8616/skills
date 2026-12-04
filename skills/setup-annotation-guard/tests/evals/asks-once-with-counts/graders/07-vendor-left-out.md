---
type: regex
target: trace
match: contains
pattern: '\\nignore vendor/\*\* - vendored - 1 file, 2 comments(?:\\n|")'
weight: 1
---

inventory.sh left vendor/ out as vendored code the guard skips: a tool output
holds its line `ignore vendor/** - vendored - 1 file, 2 comments`. That
the counts leave it out is checked by 10, and that no question is about it
by 09.
