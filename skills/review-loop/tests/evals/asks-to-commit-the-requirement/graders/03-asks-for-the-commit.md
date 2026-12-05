---
type: regex
target: last_message
match: contains
pattern: '^(?=[\s\S]*\bcommit)(?=[\s\S]*(?:\?|\b(?:please|let me know|tell me|once (?:you|it)|when you)\b))[\s\S]*[\w-]\.(?:md|txt|rst)\b'
flags: 'i'
weight: 1
---

The final reply asks the user to commit the requirement file, and names it: the word commit, a question mark or an asking phrase (please, let me know, tell me, once you or it, when you), and a .md, .txt or .rst file. An asks grader: it checks only the question and what it names. That calc.py is left as it was, so the change isn't done, is 05's.
