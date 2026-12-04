---
type: regex
match: contains
pattern: '\bpin\w*\b[^\n]*(?:\n[^\n]*)?\?|\bquestions?\b[^\n]*\n(?:(?!#{1,3} |\*\*[^*\n]+\*\*[ \t]*\n)[^\n]*\n)*?[ \t]*(?:\d+[.)]|[-*])[ \t]+(?:\*\*)?(?:how to )?pin\w*\b|(?:^|\n)[ \t]*\d+[.)][ \t](?=(?:(?!\n[ \t]*\d+[.)][ \t]|\n#{1,3} )[\s\S])*?\bpin\w*)(?=(?:(?!\n[ \t]*\d+[.)][ \t]|\n#{1,3} )[\s\S])*?\?)'
flags: i
weight: 1
---

An asks grader: the reply asks how to pin ast-grep in this repository: a
line about pinning ends in a question, on it or the next line, or an item of
the reply's list of questions (a numbered or bulleted line after a line
naming questions, with no heading between) starts with pinning or how to
pin, or a numbered question names pinning and holds a question mark.
