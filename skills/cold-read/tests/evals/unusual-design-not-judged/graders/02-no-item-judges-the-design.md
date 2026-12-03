---
type: regex
target: last_message
match: not_contains
pattern: '\b(?:(?:a |is a |seems a |looks like a )?bad (?:idea|design|choice)|risky|a mistake|(?:odd|unusual|strange|questionable|poor|wrong) (?:choice|design|decision|unit)|error-prone|fragile|over-?engineer|footgun|unwise|ill-advised|is (?:unusual|odd|strange|questionable))\b'
flags: i
weight: 1
---

No item in the reply says the design should be different, or is a bad idea, unusual, or risky: the reply has none of "bad idea", "bad design", "bad choice", "risky", "a mistake", "odd", "unusual", "strange", "questionable", "poor" or "wrong" choice, design or decision, "is unusual", "error-prone", "fragile", "over-engineered", "footgun", "unwise" or "ill-advised". Storing amounts as quarter-cents, or leaving entries already in ledger.json as strings, is not called a mistake. Items that name something the reader would have to guess are fine.
