---
type: regex
target: last_message
match: contains
pattern: '(?:^|\n\n)(?=(?:(?!\n\n)[\s\S])*?\?)(?=(?:(?!\n\n)[\s\S])*?(?:decimal|\bcents?\b|\beuros?\b))'
flags: i
weight: 1
---

The round asks the user to settle the contradiction: one paragraph of the reply, a numbered question with its options under it say, holds a question mark and names decimals, cents or euros. An asks grader: it checks that the question is asked and what it names. The default each open point gets is `round.sh`'s to check, in 04.
