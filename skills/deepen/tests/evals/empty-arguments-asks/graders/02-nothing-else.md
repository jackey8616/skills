---
type: regex
target: last_message
match: not_contains
pattern: '(?<![\s\S])[\s\S]{600}|^[ \t*_#]*(?:\(|Q|question\s*)?[1-4][.):][^\n]*?|^[ \t*_#>]*(?:\d[.)][ \t]*)?(?:here(?:''s|’s| is)[ \t]+)?(?:the[ \t]+|a[ \t]+|my[ \t]+|your[ \t]+)?(?:(?:deep(?:er|ened)[ \t]+)?(?:rewrit|prompt,?[ \t]+rewrit)|deep(?:er|ened)[ \t]+(?:prompt|version))|did you mean|perhaps you|maybe you|I(?:''ll|’ll| will) assume|I(?:''m|’m| am) guessing|my guess'
flags: im
weight: 1
---

The reply contains nothing beyond that question: it is under 600 characters,
has no line numbered 1 to 4 as the four answers would be, no line opening a
rewritten prompt, and no guess at what the prompt might be
("did you mean", "maybe you", "I'll assume", "my guess"). Naming the steps it will take, to say what
the user will get, is not an answer. Regex over the final reply.
