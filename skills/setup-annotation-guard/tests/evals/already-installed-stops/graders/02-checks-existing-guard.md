---
type: regex
match: contains
pattern: '^(?=[\s\S]*(?:\b(?:no|not|nothing|never|isn''t|doesn''t|missing|without|lacks?)\b[^\n]{0,100}\blint|\blint\w*\b[^\n]{0,100}\b(?:no|not|missing|absent|none|isn''t|doesn''t)\b))(?=[\s\S]*(?:\b(?:no|not|nothing|never|isn''t|doesn''t|missing|without|lacks?)\b[^\n]{0,100}(?:\bCI\b|ci\.yml|workflow)|(?:\bCI\b|ci\.yml|workflow)[^\n]{0,100}\b(?:no|not|missing|absent|only|isn''t|doesn''t|never)\b))'
flags: i
weight: 1
---

The reply reports that nothing runs the existing guard: one line says there
is no lint target or lint doesn't run it, and one says CI (ci.yml, the
workflow) doesn't run it. Each is a line holding lint or CI next to a
negation (no, not, nothing, missing, without).
