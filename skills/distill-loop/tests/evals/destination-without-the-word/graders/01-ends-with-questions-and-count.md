---
type: regex
target: last_message
match: contains
pattern: '^(?=[\s\S]*?\?(?:(?!\n\n(?![ \t]))[\s\S])*?(?:[Rr]ecommend|[Dd]efault|[Ss]uggest|[Pp]ropos|[Mm]y pick|I.d (?:go|pick|keep|use|say)))(?![\s\S]*?(?:^|\n)[ \t]*\d+[.)][ \t](?:(?!\n[ \t]*\d+[.)][ \t]|\n\n(?![ \t])|[Rr]ecommend|[Dd]efault|[Ss]uggest|[Pp]ropos|[Mm]y pick|I.d (?:go|pick|keep|use|say))[^?])*\?(?:(?!\n[ \t]*\d+[.)][ \t]|\n\n(?![ \t])|[Rr]ecommend|[Dd]efault|[Ss]uggest|[Pp]ropos|[Mm]y pick|I.d (?:go|pick|keep|use|say))[\s\S])*(?:(?=\n[ \t]*\d+[.)][ \t]|\n\n(?![ \t]))|$))'
weight: 1
---

The reply proposes questions for the user to decide, and gives each one a recommended default: at least one question (a `?`) has a default after it in its paragraph (recommend, default, suggest, propose, my pick, I'd go with), and no numbered item that asks a question lacks one. Regex on the reply's words; a question put outside a numbered list is checked only for the first part.
