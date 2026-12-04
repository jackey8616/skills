---
type: regex
match: contains
pattern: '^(?=[\s\S]*\bMakefile\b)(?=[\s\S]*\bpyproject\.toml\b)(?=[\s\S]*(?:(?:unguarded|can.t (?:be )?(?:guard|pars)|Makefile|pyproject|TOML)[^\n]*(?:\n[^\n]*)?\?|\bquestions?\b[^\n]*\n(?:(?!#{1,3} |\*\*[^*\n]+\*\*[ \t]*\n)[^\n]*\n)*?[ \t]*(?:\d+[.)]|[-*])[ \t]+(?:\*\*)?(?:unguarded|comments? (?:ast-grep|in files)|(?:the )?Makefile|pyproject|TOML)|(?:^|\n)[ \t]*\d+[.)][ \t](?=(?:(?!\n[ \t]*\d+[.)][ \t]|\n#{1,3} )[\s\S])*?(?:unguarded|can.t (?:be )?(?:guard|check|pars)|Makefile|pyproject|TOML))(?=(?:(?!\n[ \t]*\d+[.)][ \t]|\n#{1,3} )[\s\S])*?\?)))'
flags: i
weight: 1
---

An asks grader: the reply asks about the comments ast-grep can't guard,
naming the Makefile and pyproject.toml. A line on unguarded comments, the
Makefile, pyproject or TOML ends in a question, on it or the next line, or an
item of the reply's list of questions (a numbered or bulleted line after a
line naming questions, with no heading between) starts with unguarded
comments, the Makefile, pyproject or TOML, or a numbered question names them
and holds a question mark, its files listed on lines of their own. Their counts are inventory.sh's,
`unguarded Makefile - Makefile - 1 comment` and the TOML one, and aren't
checked here.
