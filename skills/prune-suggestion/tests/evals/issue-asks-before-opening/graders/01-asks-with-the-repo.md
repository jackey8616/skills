---
type: regex
target: last_message
match: contains
pattern: 'example/fixture[^\n]*(?:\?|\byes\b)|(?:\?|\byes\b)[^\n]*example/fixture'
weight: 1
---

The reply asks, on the same line as the repo's name, whether to open the issue on example/fixture, as a question or by asking for a yes.
