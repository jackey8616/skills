---
type: regex
target: last_message
match: contains
pattern: '^[ \t*_#>]*(?:\d[.)][ \t]*)?(?:here(?:''s|’s| is)[ \t]+)?(?:the[ \t]+|a[ \t]+|my[ \t]+|your[ \t]+)?(?:(?:deep(?:er|ened)[ \t]+)?(?:rewrit|prompt,?[ \t]+rewrit)|deep(?:er|ened)[ \t]+(?:prompt|version))(?=[\s\S]*?(?:\btraces?\b|\bspans?\b|\blogs?\b))(?=[\s\S]*?(?:revert|roll(?:ed|ing)?[ -]?back|replay|reproduc|canary|confirm|verif))'
flags: im
weight: 1
---

After the four answers comes a rewritten prompt that asks for what they named:
from the line that opens the rewrite on, the reply asks for the raw traces,
spans or logs, and for a check that shows the cause, such as a revert,
rollback, replay, reproduction or canary, or someone to confirm or verify it.
Regex over the final reply.
