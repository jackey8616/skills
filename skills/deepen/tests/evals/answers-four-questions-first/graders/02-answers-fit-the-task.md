---
type: regex
target: last_message
match: contains
pattern: '(?<![\s\S])(?=(?:(?!^[ \t*_#>]*(?:\d[.)][ \t]*)?(?:here(?:''s|’s| is)[ \t]+)?(?:the[ \t]+|a[ \t]+|my[ \t]+|your[ \t]+)?(?:(?:deep(?:er|ened)[ \t]+)?(?:rewrit|prompt,?[ \t]+rewrit)|deep(?:er|ened)[ \t]+(?:prompt|version)))[\s\S])*?(?:\btraces?\b|\bspans?\b|\blogs?\b))(?=(?:(?!^[ \t*_#>]*(?:\d[.)][ \t]*)?(?:here(?:''s|’s| is)[ \t]+)?(?:the[ \t]+|a[ \t]+|my[ \t]+|your[ \t]+)?(?:(?:deep(?:er|ened)[ \t]+)?(?:rewrit|prompt,?[ \t]+rewrit)|deep(?:er|ened)[ \t]+(?:prompt|version)))[\s\S])*?(?:deploy|release|change[ -]?log|config(?:uration)? change))(?=(?:(?!^[ \t*_#>]*(?:\d[.)][ \t]*)?(?:here(?:''s|’s| is)[ \t]+)?(?:the[ \t]+|a[ \t]+|my[ \t]+|your[ \t]+)?(?:(?:deep(?:er|ened)[ \t]+)?(?:rewrit|prompt,?[ \t]+rewrit)|deep(?:er|ened)[ \t]+(?:prompt|version)))[\s\S])*?(?:\bp50\b|\bp9\d|percentile|tail latency))'
flags: im
weight: 1
---

The answers are specific to explaining a rise in API latency, not advice that
would fit any writing task: before the rewritten prompt, the reply names raw
sources such as request traces, spans or logs, the deploy, release or config-
change history, and latency percentiles (p50, p95, p99, "percentile" or tail
latency). Regex over the final reply, up to the line that opens the rewrite.
