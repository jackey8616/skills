---
type: regex
match: contains
pattern: '^#{1,3} *Directives removed[^\n]*\n(?:(?!#{1,3} )[^\n]*\n)*?[^\n]*eslint-disable-next-line[^\n]*(?:\beslint\b(?!-)|not configured|no config)'
flags: im
weight: 1
---

The reply lists eslint-disable-next-line under its Directives removed
heading, on a line that names ESLint or says its tool isn't configured.
