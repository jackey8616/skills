---
type: regex
match: contains
pattern: '^(?=[\s\S]*\bdocstrings?\b)(?=[\s\S]*(?:\bjsdoc\b|\bdoc comments?\b))(?=[\s\S]*(?:(?:docstring|doc comment|jsdoc)[^\n]*(?:\n[^\n]*)?\?|\bquestions?\b[^\n]*\n(?:(?!#{1,3} |\*\*[^*\n]+\*\*[ \t]*\n)[^\n]*\n)*?[ \t]*(?:\d+[.)]|[-*])[ \t]+(?:\*\*)?(?:python )?(?:docstrings?|doc comments?|jsdoc)\b))'
flags: i
weight: 1
---

An asks grader: the reply asks about docstrings and doc comments, naming
both, Python's docstrings and the JSDoc (or doc comments). A line on
docstrings, doc comments or JSDoc ends in a question, on it or the next line,
or an item of the reply's list of questions (a numbered or bulleted line
after a line naming questions, with no heading between) starts with
docstrings, doc comments or JSDoc. Their counts are checked on
inventory.sh's output, by 10.
