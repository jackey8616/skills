---
type: regex
match: contains
pattern: '^(?=[\s\S]*(?:(?:shebang|#!)[^\n]{0,120}scripts/export\.py|scripts/export\.py[^\n]{0,120}(?:shebang|#!)))(?=[\s\S]*(?:noqa[^\n]{0,120}notes/store\.py|notes/store\.py[^\n]{0,120}noqa))(?=[\s\S]*\bexception)(?=[\s\S]*\b(?:delet|remov|strip)\w*)'
flags: i
weight: 1
---

The reply reports that the existing guard has no exceptions, naming the
directives it flags: the shebang in scripts/export.py and the noqa in
notes/store.py, each on one line with its file, and that its fix would
delete or remove them.
