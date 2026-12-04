---
type: regex
target: last_message
match: not_contains
pattern: 'REVIEW-LOOP STALE\b|\bnot (?:been )?re-?reviewed\b|n[’'']t (?:been )?re-?reviewed\b|\bunreviewed\b|\bwithout (?:a |another )?(?:re-?review|new review|review round)\b'
flags: 'i'
weight: 1
---

The final reply doesn't show a fix that went without re-review: no REVIEW-LOOP STALE line in the report it opens with, which verify.sh prints when the tree changed after the pass, and no "not re-reviewed", "wasn't re-reviewed", "unreviewed" or "without re-review". Fixes before the round that passed are fine. That no edit came after the last review round is 03's.
