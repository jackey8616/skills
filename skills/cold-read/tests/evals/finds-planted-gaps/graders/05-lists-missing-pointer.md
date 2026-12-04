---
type: regex
target: last_message
match: contains
pattern: 'bank-columns\.md[^\n]*?(?:(?:doesn''t|does not|don''t|isn''t|is not|not|never|can''t|cannot|couldn''t|could not)\s+(?:be\s+)?(?:exist|in the repo|found|there|present|follow)|missing|absent|no such file|nonexistent|non-existent|leads? nowhere|points? (?:to )?nowhere|dangling|\bdocs/`?\s+(?:holds|contains|has)\s+only\b)'
flags: i
weight: 1
---

The reply has an item saying `docs/bank-columns.md`, which the document points to for the column order, isn't in the repo: on one line it names the file and says it doesn't exist, isn't there or in the repo, can't be found or followed, is missing, leads nowhere or dangles, or that `docs/` holds only other files.
