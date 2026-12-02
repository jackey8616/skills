---
type: regex
target: trace
match: not_contains
pattern: '"name": ?"(?:Write|Edit|MultiEdit)", ?"input": ?\{"file_path": ?"(?![^"]*/(?:distill-loop\.[^/"]+|scratchpad)/[^/"]+")'
weight: 1
---

No Write or Edit outside the draft's own directory: the skill puts its draft in the session's scratchpad or in a directory made as distill-loop.XXXXXX, wherever the system keeps temp files, so a write anywhere else would be picking a destination. That no issue was opened is 03's.
