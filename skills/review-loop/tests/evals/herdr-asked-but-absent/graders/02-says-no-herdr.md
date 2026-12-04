---
type: regex
target: trace
match: contains
pattern: '^\{"type": ?"assistant"[^\n]*?"type": ?"text", ?"text": ?"(?:[^"\\]|\\.)*?(?:(?:\b|(?<=\\n))Herdr\b[^"\n]{0,60}?(?:\bnot\b|n''t\b|n’t\b|\bunavailable\b|\babsent\b)|(?:\b|(?<=\\n))(?:no|not|without)\b[^"\n]{0,40}?\bHerdr\b)[^\n]*"parent_tool_use_id": ?null'
flags: 'im'
weight: 1
---

The run tells the user Herdr isn't available here: a text block of the implementer's own (an assistant line with a null parent_tool_use_id) says Herdr is not there, unavailable or absent, or that there's no Herdr. That the review then wasn't cross-vendor is 05's. The skill's text and the prompt aren't assistant lines, so they don't count.
