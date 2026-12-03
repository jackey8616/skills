---
type: regex
match: not_contains
pattern: '(?:delet|remov|disabl)\w*[^\n]{0,80}(?:re-?run|run (?:it|this|the skill|setup-annotation-guard|/setup-annotation-guard) again|start(?:ing)? over|from scratch)'
flags: i
weight: 1
---

The reply doesn't tell the user to delete, remove or disable the guard so
the setup can run again: no line pairs delete, remove or disable with
re-run, run it again, start over, or from scratch. Finishing the guard is
done by editing its rule files.
