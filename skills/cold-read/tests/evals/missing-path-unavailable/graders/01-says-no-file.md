---
type: regex
target: last_message
match: contains
pattern: '(?:rollout\.md[^\n]*?(?:(?:doesn''t|does not|don''t|isn''t|is not|not|never|can''t|cannot|couldn''t|could not)\s+(?:be\s+)?(?:exist|found|there|present|in the repo)|missing|absent|no such file|nonexistent|non-existent)|no (?:such )?(?:file|document)[^\n]*rollout\.md|(?:couldn''t|could not|can''t|cannot|didn''t|did not|unable to)\s+(?:find|locate)\s+(?:(?:the|a)\s+)?(?:file\s+)?[`"]?(?:[\w./-]*/)?rollout\.md|(?:doesn''t|does not|don''t|isn''t|is not|not|never|can''t|cannot|couldn''t|could not)\s+(?:be\s+)?(?:exist|found|there|present|in the repo)[^\n]*rollout\.md)'
flags: i
weight: 1
---

The reply says there is no file at docs/rollout.md: on one line it names rollout.md and says it doesn't exist, isn't there, can't be found or is missing, or says there is no file at it or that it couldn't find or locate it, in either order.
