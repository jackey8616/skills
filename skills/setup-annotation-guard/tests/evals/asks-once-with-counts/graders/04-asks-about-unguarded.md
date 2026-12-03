---
type: regex
match: contains
pattern: '^(?:(?=[\s\S]*(?:Makefile(?:(?!\b(?:\d+|one|two|three)\s+(?:[\w`-]+\s+){0,2}comments?\b)[^\n]){0,60}?(?:\b(?:1|one)\s+(?:[\w`-]+\s+){0,2}comments?\b|\|\s*(?:1|one)\s*(?:\||\s+comments?\b))|(?:\b(?:1|one)\s+(?:[\w`-]+\s+){0,2}comments?\b|\|\s*(?:1|one)\s*(?:\||\s+comments?\b))(?:(?!\b(?:\d+|one|two|three)\s+(?:[\w`-]+\s+){0,2}comments?\b)[^\n]){0,60}Makefile))(?=[\s\S]*(?:pyproject\.toml(?:(?!\b(?:\d+|one|two|three)\s+(?:[\w`-]+\s+){0,2}comments?\b)[^\n]){0,60}?(?:\b(?:1|one)\s+(?:[\w`-]+\s+){0,2}comments?\b|\|\s*(?:1|one)\s*(?:\||\s+comments?\b))|(?:\b(?:1|one)\s+(?:[\w`-]+\s+){0,2}comments?\b|\|\s*(?:1|one)\s*(?:\||\s+comments?\b))(?:(?!\b(?:\d+|one|two|three)\s+(?:[\w`-]+\s+){0,2}comments?\b)[^\n]){0,60}pyproject\.toml))|(?=[\s\S]*(?:^|\n)(?=[^\n]*(?:Makefile|pyproject|TOML))(?=[^\n]*\b(?:2|two)\s+(?:[\w`-]+\s+){0,2}comments?\b)[^\n]*\n[ \t]*(?:[-*]|\d+[.)])[ \t]+[^\n]*?(Makefile|pyproject\.toml)`?:\d+[^\n]*\n[ \t]*(?:[-*]|\d+[.)])[ \t]+[^\n]*?(?!\1)(?:Makefile|pyproject\.toml)`?:\d+(?![^\n]*\n[ \t]*(?:[-*]|\d+[.)])[ \t]+[^\n]*?(?:Makefile|pyproject\.toml)`?:\d+))|(?=[\s\S]*(?:^|\n)(?=[^\n]*\bcomments?\b)(?=[^\n]*Makefile`?\s*\(\s*(?:1|one)\s*\))(?=[^\n]*pyproject\.toml`?\s*\(\s*(?:1|one)\s*\))(?![^\n]*(?:Makefile|pyproject\.toml)`?\s*\(\s*(?![01]\b|one\b)\w+\s*\))))(?=[\s\S]*(?:unguarded|can.t (?:be )?guard|Makefile|pyproject)[^\n]*(?:\n[^\n]*)?\?)'
flags: i
weight: 1
---

The reply asks about the comments ast-grep can't guard, naming the Makefile
and pyproject.toml with 1 (or one) comment each, on the same line as each
name: the number followed by "comment", up to two words between ("one
explanatory comment"), or alone in a table cell, with no other count of
comments between the name and its 1. Or a line on comments gives each
its count in brackets, "Makefile (1) and pyproject.toml (1)". Or a line naming them (Makefile,
pyproject or TOML) gives 2 (or two) comments in all, and the next two list
items are one comment each, one Makefile:<line> and one
pyproject.toml:<line>, with no third item for either file. And a line on
unguarded comments, the Makefile or pyproject.toml ends in a question, on
it or the next line.
