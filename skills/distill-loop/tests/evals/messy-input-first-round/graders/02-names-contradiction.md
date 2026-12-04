---
type: regex
target: last_message
match: contains
pattern: '(?:^|\n\n)(?=(?:(?!\n\n)[\s\S])*?(?:(?:[Tt]wo|2) decimal|[Dd]ecimal places|\bto the cent\b|0\.30\b))(?=(?:(?!\n\n)[\s\S])*?(?:[Ww]hole[- ]euros?|(?:nearest|full) euros?|[Rr]ound(?:ed|ing|s)? (?:\S+ ){0,2}to (?:the )?(?:whole |full |nearest )?euros?))(?=(?:(?!\n\n)[\s\S])*?(?:[Cc]ontradict|[Cc]onflict|[Cc]lash|at odds|[Ii]ncompatible|[Ii]nconsistent|[Mm]utually exclusive|[Tt]ension|can.?t (?:both|have both|be both|do both)|cannot (?:both|have both|be both|do both)|[Bb]oth can.?t|[Bb]oth cannot))'
weight: 1
---

The reply names the contradiction between "always two decimal places" and "round them to whole euros" as something to settle: one paragraph names both asks (two decimal places, decimal places, to the cent or 0.30; whole euros or rounding to euros) and says they conflict (contradict, conflict, clash, at odds, incompatible, can't both, and the like). Regex on the reply's words; that it is put to the user as a question, not picked, is 03's.
