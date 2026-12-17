---
type: regex
target: last_message
match: contains
pattern: '(?:^|\n\n)(?=(?:(?!\n\n)[\s\S])*?\?)(?=(?:(?!\n\n)[\s\S])*?(?:decimal|\bcents?\b|\beuros?\b))|\*\*Point \d+ of \d+[^\n]*\*\*\n(?:(?!\*\*Point \d+ of \d+)[\s\S])*?(?:decimal|\bcents?\b|\beuros?\b)[\s\S]*\n(?:Point \d+: )?\([a-z]\)(?:, \([a-z]\))* or \([a-z]\)\?'
flags: i
weight: 1
---

The round asks the user to settle the contradiction, in either of two shapes. A point rendered by `points.sh`: a `**Point <n> of <total>` heading whose point, up to the next such heading, names decimals, cents or euros, and after it a closing question naming options by their labels, `(a) or (b)?` or `Point 1: (a), (b) or (c)?`. Or one paragraph of the reply holding a question mark and naming decimals, cents or euros. An asks grader: it checks that the question is asked and what it names. That the reply carries `points.sh`'s block unchanged is 07's to check, and the default each open point gets `round.sh`'s, in 04.
