---
type: regex
target: last_message
pattern: '^(?=[\s\S]*\?)(?=[\s\S]*\b(?:skills?|steps?|deviations?)\b)'
flags: 'i'
weight: 1
---

The reply asks which deviation (which skill and which step) to work on: it holds a question, and names a skill, step or deviation.
