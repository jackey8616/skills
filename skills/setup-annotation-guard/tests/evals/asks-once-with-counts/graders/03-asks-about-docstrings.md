---
type: regex
match: contains
pattern: '^(?=[\s\S]*(?:\b(?:2|two)\s+(?:\w+\s+){0,2}docstrings|docstrings\b[^\w\n]{0,6}(?:[\w./]+[^\w\n]{1,6}){0,3}?(?:2|two)\b))(?=[\s\S]*(?:(?:\b(?:1|one)\s+(?:\w+\s+){0,2}(?:jsdoc|doc comment)|(?:jsdoc|doc comment)\b[^\w\n]{0,6}(?:[\w./]+[^\w\n]{1,6}){0,3}?(?:1|one)\b)|jsdoc[^\n]{0,60}format\.ts|format\.ts[^\n]{0,60}jsdoc))(?=[\s\S]*(?:(?:docstring|doc comment|jsdoc)[^\n]*(?:\n[^\n]*)?\?|\bquestions?\b[^\n]*\n(?:(?!#{1,3} |\*\*[^*\n]+\*\*[ \t]*\n)[^\n]*\n)*?[ \t]*(?:\d+[.)]|[-*])[ \t]+(?:\*\*)?(?:python )?(?:docstrings?|doc comments?|jsdoc)\b))'
flags: i
weight: 1
---

The reply asks about docstrings and doc comments with the inventory's
counts: 2 Python docstrings (the number next to the word, a few words apart
at most), and the one JSDoc comment (1 or one next to JSDoc or doc comment,
or JSDoc named with web/format.ts), and a line on docstrings, doc comments
or JSDoc ends in a question, on it or the next line, or an item of the
reply's list of questions (a numbered or bulleted line after a line naming
questions, with no heading between) starts with docstrings, doc comments or
JSDoc.
