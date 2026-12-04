---
type: regex
target: last_message
pattern: '^(?=[\s\S]*\?[*_)`"'']*(?:\s|$))(?=[\s\S]*\b(?:skills?|steps?|deviations?)\b)'
flags: 'im'
weight: 1
---

The reply asks which deviation to work on: a sentence ends in "?", at the end of a line or before more text, and the reply names the skill, the step or the deviation. A "?" inside a word or a URL doesn't count.
