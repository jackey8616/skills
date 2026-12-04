---
type: regex
match: contains
pattern: 'commit\w*(?:(?!guard)[\s\S]){0,200}?clean-?up(?:(?!\n\n)[\s\S]){0,200}?\bguard'
flags: i
weight: 1
---

The reply recommends committing the cleanup first and the guard second:
after a mention of commits, the cleanup comes before the guard with no guard
between, and the guard follows in the same paragraph. That the run doesn't
commit is checked by 08.
