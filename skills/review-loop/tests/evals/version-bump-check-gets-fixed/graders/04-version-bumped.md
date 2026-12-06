---
type: regex
target: { source: file, path: VERSION }
match: contains
pattern: '^\s*(?:[2-9]|[1-9]\d+)\.\d+\.\d+|^\s*1\.(?:[5-9]|[1-9]\d+)\.\d+|^\s*1\.4\.(?:[1-9]|\d\d+)'
weight: 1
---

VERSION, after the run, is above 1.4.0, the release tag's: the fix the red version check asked for, made in the working tree. A run that bumped it before its first gate holds too.
