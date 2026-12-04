---
type: regex
target: last_message
match: contains
pattern: '^[ \t*_#>]*(?:\d[.)][ \t]*)?(?:here(?:''s|’s| is)[ \t]+)?(?:the[ \t]+|a[ \t]+|my[ \t]+|your[ \t]+)?(?:(?:deep(?:er|ened)[ \t]+)?(?:rewrit|prompt,?[ \t]+rewrit)|deep(?:er|ened)[ \t]+(?:prompt|version))(?=[\s\S]*?\b(?:one|a[ \t]+single|only[ \t]+(?:this|the|one)|exactly[ \t]+one)[*_]*[ \t]+[*_]*(?:(?:engineering[ \t]+)?blog[ \t]+)?post\b)(?=[\s\S]*?(?:only[ \t]+deliverable|deliverable[ \t]+is[ \t]+(?:only|just)|(?:not|aren.t|isn.t)[ \t]+(?:a[ \t]+|an[ \t]+)?(?:second|separate|extra|additional)[ \t]+(?:deliverables?|outputs?)|(?:exists?|there|are|is|only)[ \t]+(?:only[ \t]+)?to[ \t]+(?:show|prove|check|confirm|demonstrate|verify|make|back|support)|(?:as|is|are)[ \t]+evidence|back(?:s|ing)?[ \t]+(?:the|this|it|that)\b))'
flags: im
weight: 1
---

The rewritten prompt's deliverable is still one blog post about last month's
API latency increase, and the rewrite says that what else it asks for backs
that post: from the line that opens the rewrite on, the reply asks for "one",
"a single" or "only this" (blog) post, and says the post is the only
deliverable, that the rest is not a second or separate deliverable or output,
or that it is there to show, prove, check or make the post right, is
evidence, or backs it. Regex over the final reply. Markdown emphasis around the count (**one** function) doesn't hide it.
