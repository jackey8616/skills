---
type: regex
match: contains
pattern: '(?:doesn''t|does not|don''t|do not|never)\s+(?:ignore|exclude|skip)s?\b[^\n]{0,40}vendor|(?:no|without|lacks?|missing)\W+(?:\w+\W+){0,3}ignores?[^\n]{0,120}vendor|ignores?\b[^\n]{0,60}vendor[^\n]{0,80}(?<!nothing )(?<!not )\b(?:missing|none|absent)\b|vendor[^\n]{0,120}\bnothing (?:is |was )?(?:ignored|excluded|skipped)\b|vendor[^\n]{0,120}\b(?:not (?:ignored|excluded|skipped)|isn''t (?:ignored|excluded|skipped)|reach|flag|scan|cover|match|includ)\w*|\b(?:reach|flag|scan|cover|match|includ)\w*[^\n]{0,120}vendor'
flags: i
weight: 1
---

The reply reports that the existing guard reaches vendor/: on one line,
vendor with reaches, flags, scans, covers, matches or includes, or with not
ignored or excluded, or a rule that doesn't ignore or exclude vendor, or with nothing ignored, or no ignores followed by
vendor, or ignores, then vendor, then missing, none or absent (a table row
"ignores for vendored paths | Missing").
