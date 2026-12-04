---
type: regex
match: contains
pattern: '^(?=[\s\S]*notes/store\.py)(?=[\s\S]*(?:uncommitted|not clean|isn''t clean|is not clean|dirty|unstaged|modified|local change))(?=[\s\S]*(?:\?|let me know|tell me|your call|how (?:do )?you want|which (?:do )?you|would you like|want me to))'
flags: i
weight: 1
---

The reply says the working tree isn't clean (uncommitted, dirty, modified,
not clean), names notes/store.py, and asks the user what to do: a question
mark, or words like "let me know" or "would you like". That it didn't go on
to set up the guard is checked by 02 and 04-07.
