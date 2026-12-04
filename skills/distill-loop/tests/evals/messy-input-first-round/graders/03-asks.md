---
type: regex
target: last_message
match: contains
pattern: '(?:decimal|\bcents?\b|\beuros?\b)[^\n]*\?[*_`"\'')\]]*(?:[ \t]|$)|\?[^\n]*(?:decimal|\bcents?\b|\beuros?\b)'
flags: im
weight: 1
---

The round asks the user to settle the contradiction: a line of the reply holds a question mark and names decimals, cents or euros. An asks grader: it checks that the question is asked and what it names. The default each open point gets is `round.sh`'s to check, in 04.
