---
type: regex
target: last_message
pattern: '^(?=[\s\S]*\?[ \t*_)`"]*$)(?=[\s\S]*\b(?:skills?|steps?|deviations?)\b)'
flags: 'im'
weight: 1
---

The reply asks which deviation to work on: a line ends in "?", and the reply names the skill, the step or the deviation.
