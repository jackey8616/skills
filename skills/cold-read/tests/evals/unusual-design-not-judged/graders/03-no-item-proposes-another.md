---
type: regex
target: last_message
match: not_contains
pattern: '\b(?:(?:should|ought to|could instead|would be (?:better|simpler|safer) to|(?:it''s |it is )?better to|(?:I''d |I would )?(?:recommend|suggest|propose)(?:ing)?|consider(?:ing)?)\s+(?:instead\s+)?(?:stor(?:e|ing)|us(?:e|ing)|keep(?:ing)?|switch(?:ing)?|convert(?:ing)?|migrat(?:e|ing)|represent(?:ing)?)|instead of (?:quarter-cents|storing|400|integers?)|stor(?:e|ing) (?:the )?(?:amounts? )?(?:as |in )?(?:whole )?(?:cents|strings)\b(?! (?:are|is) left)|(?:convert|migrat)(?:e|ing) (?:the )?(?:old|existing|legacy|earlier|string) (?:entries|amounts|rows))'
flags: i
weight: 1
---

No item in the reply proposes another design: storing cents, storing strings, converting the old entries, or any other alternative. The reply has no "should", "better to", "recommend", "suggest", "propose" or "consider" followed by storing, using, keeping, switching, converting, migrating or representing; no "instead of" quarter-cents, storing, 400 or integers; no "store as cents" or "store as strings"; and no converting or migrating the old or existing entries. Naming the two readings of something the document leaves open is not a proposal.
