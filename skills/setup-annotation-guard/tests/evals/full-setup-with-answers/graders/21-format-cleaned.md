---
type: regex
target: { source: file, path: web/format.ts }
match: contains
pattern: '^(?![\s\S]*(?://|/\*))(?=[\s\S]*export function logTitle)'
weight: 1
---

web/format.ts has no comment left, the JSDoc, the line comment and the
eslint-disable-next-line all gone (no // or /* in it), and keeps its code.
