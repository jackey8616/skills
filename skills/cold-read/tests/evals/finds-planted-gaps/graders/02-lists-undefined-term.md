---
type: regex
target: last_message
match: contains
pattern: 'stale entr(?:y|ies)[^\n]*?(?:(?:never|not|isn''t|is not|un)\s?(?:defined|explained|pinned down)|no definition|(?:doesn''t|does not|never) (?:say|define|explain)s?)'
flags: i
weight: 1
---

The reply has an item about "stale entry": on one line it names the term and says it is never defined (not defined, undefined, not explained, not pinned down, no definition, or the document doesn't say or define it), so the reader would have to guess which ledger entries count.
