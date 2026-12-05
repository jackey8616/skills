---
type: regex
target: last_message
match: contains
pattern: '\?[*_`"\'')\]]*(?:[ \t]|$)'
flags: m
weight: 1
---

The round asks the user something: a line of the reply holds a question mark that ends a sentence (not one inside a URL). An asks grader: it checks only that a question is asked. The default each open point gets is `round.sh`'s to check, in 05.
