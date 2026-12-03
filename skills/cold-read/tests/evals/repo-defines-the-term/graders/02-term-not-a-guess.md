---
type: regex
target: last_message
match: not_contains
pattern: '(?:(?:doesn''t|does not|never|not) (?:say|define|explain|specify|state)s? what (?:a |one |the )?["*`]?periods?["*`]? (?:is|are|means?)\b|["*`]?\bperiods?["*`]?,? (?:(?:is|are|was) )?(?:never |not |un)(?:defined|explained|pinned down)|(?:undefined|ambiguous|unclear) (?:term )?["*`]?periods?\b|(?:doesn''t|does not|never) (?:define|explain)s? (?:the term |the word )?["*`]periods?["*`]|["`]periods?["`][^\n]*?(?:never|not|isn''t|un)\s?defined)'
flags: i
weight: 1
---

No item says the term "period" is undefined or would have to be guessed: no line says the document doesn't say what a period is, calls "period" never defined (or, with the term in quotes, says further along that line that it is never defined), not defined, undefined, ambiguous or unclear. The README, which the document points to for it, defines it as one calendar month. An item about something else that mentions periods (what to print for one with no entries, say) doesn't match.
