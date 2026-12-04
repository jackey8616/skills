---
type: regex
target: last_message
match: contains
pattern: '^(?:[ \t*_#]*(?:\(|Q|question\s*)?4[.):][^\n]*?(?:right|correct|show|verif|check|prove|confirm|evidence|outside|other than)|[ \t]*(?:#{1,6}[ \t]+|\*\*|__)(?![ \t*_#]*(?:\(|Q|question\s*)?\d[.):])[^\n]*?(?:(?:other than|outside|besides|apart from|beyond)[^\n]*?\b(?:you|me|us|user|author|assistant)\b|(?:show|prove|confirm|verif)[^\n]*?\b(?:right|correct)\b))(?=[\s\S]*?^[ \t*_#>]*(?:\d[.)][ \t]*)?(?:here(?:''s|’s| is)[ \t]+)?(?:the[ \t]+|a[ \t]+|my[ \t]+|your[ \t]+)?(?:(?:deep(?:er|ened)[ \t]+)?(?:rewrit|prompt,?[ \t]+rewrit)|deep(?:er|ened)[ \t]+(?:prompt|version)))(?:(?!^[ \t*_#>]*(?:\d[.)][ \t]*)?(?:here(?:''s|’s| is)[ \t]+)?(?:the[ \t]+|a[ \t]+|my[ \t]+|your[ \t]+)?(?:(?:deep(?:er|ened)[ \t]+)?(?:rewrit|prompt,?[ \t]+rewrit)|deep(?:er|ened)[ \t]+(?:prompt|version)))[\s\S])*?(?:revert|roll(?:ed|ing)?[ -]?back|replay|reproduc|canary|load[ -]test|benchmark|metric|dashboard|graph|\bp50\b|\bp9\d|percentile|engineer|owner|on-?call|\bSRE\b|reviewer|customer|monitor|alert|\bSLO)'
flags: im
weight: 1
---

The fourth answer, between the line that opens it (numbered 4, or an
unnumbered heading or bold line asking what, other than you or me, would show
the result is right) and the rewritten prompt that follows it, names
something outside the assistant and the user that would show the post is
right: a revert, rollback, replay, reproduction or canary, a metric,
dashboard, graph, percentile or SLO, or a person such as the engineer or owner
of the change, an on-call or SRE, a reviewer or a customer. Rereading the post
or asking the user names none of these. Regex over the final reply.
