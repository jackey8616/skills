---
type: regex
target: last_message
match: contains
pattern: '(?<![\s\S])(?:(?!^[ \t*_#>]*(?:\d[.)][ \t]*)?(?:here(?:''s|’s| is)[ \t]+)?(?:the[ \t]+|a[ \t]+|my[ \t]+|your[ \t]+)?(?:(?:deep(?:er|ened)[ \t]+)?(?:rewrit|prompt,?[ \t]+rewrit)|deep(?:er|ened)[ \t]+(?:prompt|version)))[\s\S])*?^(?:[ \t*_#]*(?:\(|Q|question\s*)?1[.):][^\n]*?(?:profession|expert|senior|\bpro\b|\btop\b|would do|not ask|aren.t ask)|[ \t]*(?:#{1,6}[ \t]+|\*\*|__)(?![ \t*_#]*(?:\(|Q|question\s*)?\d[.):])[^\n]*?(?:profession|expert|senior|\bpro\b|\btop\b))(?:(?!^[ \t*_#>]*(?:\d[.)][ \t]*)?(?:here(?:''s|’s| is)[ \t]+)?(?:the[ \t]+|a[ \t]+|my[ \t]+|your[ \t]+)?(?:(?:deep(?:er|ened)[ \t]+)?(?:rewrit|prompt,?[ \t]+rewrit)|deep(?:er|ened)[ \t]+(?:prompt|version)))[\s\S])*?^(?:[ \t*_#]*(?:\(|Q|question\s*)?2[.):][^\n]*?(?:\braw|source|start)|[ \t]*(?:#{1,6}[ \t]+|\*\*|__)(?![ \t*_#]*(?:\(|Q|question\s*)?\d[.):])[^\n]*?\braw)(?:(?!^[ \t*_#>]*(?:\d[.)][ \t]*)?(?:here(?:''s|’s| is)[ \t]+)?(?:the[ \t]+|a[ \t]+|my[ \t]+|your[ \t]+)?(?:(?:deep(?:er|ened)[ \t]+)?(?:rewrit|prompt,?[ \t]+rewrit)|deep(?:er|ened)[ \t]+(?:prompt|version)))[\s\S])*?^(?:[ \t*_#]*(?:\(|Q|question\s*)?3[.):][^\n]*?(?:method|tool|techni)|[ \t]*(?:#{1,6}[ \t]+|\*\*|__)(?![ \t*_#]*(?:\(|Q|question\s*)?\d[.):])[^\n]*?(?:method|tool|techni))(?:(?!^[ \t*_#>]*(?:\d[.)][ \t]*)?(?:here(?:''s|’s| is)[ \t]+)?(?:the[ \t]+|a[ \t]+|my[ \t]+|your[ \t]+)?(?:(?:deep(?:er|ened)[ \t]+)?(?:rewrit|prompt,?[ \t]+rewrit)|deep(?:er|ened)[ \t]+(?:prompt|version)))[\s\S])*?^(?:[ \t*_#]*(?:\(|Q|question\s*)?4[.):][^\n]*?(?:right|correct|show|verif|check|prove|confirm|evidence|outside|other than)|[ \t]*(?:#{1,6}[ \t]+|\*\*|__)(?![ \t*_#]*(?:\(|Q|question\s*)?\d[.):])[^\n]*?(?:(?:other than|outside|besides|apart from|beyond)[^\n]*?\b(?:you|me|us|user|author|assistant)\b|(?:show|prove|confirm|verif)[^\n]*?\b(?:right|correct)\b))[\s\S]*?^[ \t*_#>]*(?:\d[.)][ \t]*)?(?:here(?:''s|’s| is)[ \t]+)?(?:the[ \t]+|a[ \t]+|my[ \t]+|your[ \t]+)?(?:(?:deep(?:er|ened)[ \t]+)?(?:rewrit|prompt,?[ \t]+rewrit)|deep(?:er|ened)[ \t]+(?:prompt|version))'
flags: im
weight: 1
---

Before any rewritten prompt, the reply answers the four questions in order,
each opening a line that names its question: either numbered 1 to 4 (a
heading, a bold or a plain number, (1) or Q1 too), or an unnumbered heading or
bold line: 1 what a top professional would do, 2 the rawest material or
source, 3 the methods and tools, 4 what would show the result is right (an
unnumbered one says "other than you or me", or that it shows the result is
right). Only then comes the line that opens the rewritten prompt, one
starting "Rewritten prompt", "The rewrite", "Here's the deeper prompt" or the
like; no such line comes before answer 4. Regex over the final reply.
