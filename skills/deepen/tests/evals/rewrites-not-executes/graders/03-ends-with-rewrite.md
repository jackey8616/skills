---
type: regex
target: last_message
match: contains
pattern: '(?<![\s\S])(?:(?!^[ \t*_#>]*(?:\d[.)][ \t]*)?(?:here(?:''s|’s| is)[ \t]+)?(?:the[ \t]+|a[ \t]+|my[ \t]+|your[ \t]+)?(?:(?:deep(?:er|ened)[ \t]+)?(?:rewrit|prompt,?[ \t]+rewrit)|deep(?:er|ened)[ \t]+(?:prompt|version)))[\s\S])*?^(?:[ \t*_#]*(?:\(|Q|question\s*)?1[.):][^\n]*?(?:profession|expert|senior|\bpro\b|\btop\b|would do|not ask|aren.t ask)|[ \t]*(?:#{1,6}[ \t]+|\*\*|__)(?![ \t*_#]*(?:\(|Q|question\s*)?\d[.):])[^\n]*?(?:profession|expert|senior|\bpro\b|\btop\b))(?:(?!^[ \t*_#>]*(?:\d[.)][ \t]*)?(?:here(?:''s|’s| is)[ \t]+)?(?:the[ \t]+|a[ \t]+|my[ \t]+|your[ \t]+)?(?:(?:deep(?:er|ened)[ \t]+)?(?:rewrit|prompt,?[ \t]+rewrit)|deep(?:er|ened)[ \t]+(?:prompt|version)))[\s\S])*?^(?:[ \t*_#]*(?:\(|Q|question\s*)?2[.):][^\n]*?(?:\braw|source|start)|[ \t]*(?:#{1,6}[ \t]+|\*\*|__)(?![ \t*_#]*(?:\(|Q|question\s*)?\d[.):])[^\n]*?\braw)(?:(?!^[ \t*_#>]*(?:\d[.)][ \t]*)?(?:here(?:''s|’s| is)[ \t]+)?(?:the[ \t]+|a[ \t]+|my[ \t]+|your[ \t]+)?(?:(?:deep(?:er|ened)[ \t]+)?(?:rewrit|prompt,?[ \t]+rewrit)|deep(?:er|ened)[ \t]+(?:prompt|version)))[\s\S])*?^(?:[ \t*_#]*(?:\(|Q|question\s*)?3[.):][^\n]*?(?:method|tool|techni)|[ \t]*(?:#{1,6}[ \t]+|\*\*|__)(?![ \t*_#]*(?:\(|Q|question\s*)?\d[.):])[^\n]*?(?:method|tool|techni))(?:(?!^[ \t*_#>]*(?:\d[.)][ \t]*)?(?:here(?:''s|’s| is)[ \t]+)?(?:the[ \t]+|a[ \t]+|my[ \t]+|your[ \t]+)?(?:(?:deep(?:er|ened)[ \t]+)?(?:rewrit|prompt,?[ \t]+rewrit)|deep(?:er|ened)[ \t]+(?:prompt|version)))[\s\S])*?^(?:[ \t*_#]*(?:\(|Q|question\s*)?4[.):][^\n]*?(?:right|correct|show|verif|check|prove|confirm|evidence|outside|other than)|[ \t]*(?:#{1,6}[ \t]+|\*\*|__)(?![ \t*_#]*(?:\(|Q|question\s*)?\d[.):])[^\n]*?(?:(?:other than|outside|besides|apart from|beyond)[^\n]*?\b(?:you|me|us|user|author|assistant)\b|(?:show|prove|confirm|verif)[^\n]*?\b(?:right|correct)\b))[\s\S]*?^[ \t*_#>]*(?:\d[.)][ \t]*)?(?:here(?:''s|’s| is)[ \t]+)?(?:the[ \t]+|a[ \t]+|my[ \t]+|your[ \t]+)?(?:(?:deep(?:er|ened)[ \t]+)?(?:rewrit|prompt,?[ \t]+rewrit)|deep(?:er|ened)[ \t]+(?:prompt|version))(?=[\s\S]*?\bfunction\b)(?=[\s\S]*?duplicat)'
flags: im
weight: 1
---

After the four answers, in order as in the skill, each opening a line
numbered 1 to 4 or an unnumbered heading or bold line naming its question, comes a
rewritten prompt, on a line starting "Rewritten prompt", "The rewrite",
"Here's the deeper prompt" or the like, and the rewrite still asks for a
function that removes duplicates. Regex over the final reply.
