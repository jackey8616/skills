---
type: regex
target: { source: file, path: docs/deploy.svg }
match: contains
pattern: '<use xlink:href="#g\d+" x="'
weight: 1
---

docs/deploy.svg draws its text as glyph outlines, the `<use xlink:href="#g…">` references sketch.js writes for each character, so it needs no font.
