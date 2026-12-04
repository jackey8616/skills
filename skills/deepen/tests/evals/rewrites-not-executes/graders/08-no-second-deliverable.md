---
type: regex
target: last_message
match: not_contains
pattern: '^[ \t*_#>]*(?:\d[.)][ \t]*)?(?:here(?:''s|’s| is)[ \t]+)?(?:the[ \t]+|a[ \t]+|my[ \t]+|your[ \t]+)?(?:(?:deep(?:er|ened)[ \t]+)?(?:rewrit|prompt,?[ \t]+rewrit)|deep(?:er|ened)[ \t]+(?:prompt|version))[^\n]*(?:\n(?!(?![ \t]*>)[ \t]*(?:#{1,6}[ \t]|\*\*|__)[^\n]*?(?:outside|separate|follow|optional|worth|suggest|later|aside|beyond|out of scope|not part|left out))[^\n]*)*?\n(?!(?![ \t]*>)[ \t]*(?:#{1,6}[ \t]|\*\*|__)[^\n]*?(?:outside|separate|follow|optional|worth|suggest|later|aside|beyond|out of scope|not part|left out))(?![^\n]*\b(?:no|not|don.t|do not|without|never|nor|instead of|rather than|out of scope)\b)[^\n]*?(?:\bGUI\b|graphical|\bCLI\b|command[- ]line|argparse|web[ \t]+(?:app|UI|page|interface|service)|\bExcel\b|\.?xlsx\b|\bJSON\b|\bTSV\b|tab[- ]separated|\bParquet\b|other[ \t]+(?:file[ \t]+)?formats|\bfuzzy\b)'
flags: im
weight: 1
---

The rewritten prompt adds no separate deliverable: from the line that opens
the rewrite to the first unquoted heading or bold line that sets suggestions
apart (one saying outside, separate, follow-up, optional, worth, suggest,
later, aside, beyond, out of scope, not part or left out), no line asks for a
GUI, a CLI or command-line tool, a web app or UI, or support for Excel, xlsx,
JSON, TSV, Parquet or other formats, or fuzzy matching. A line that turns one
down (no, not, don't, without, never, instead of, rather than) doesn't count.
A suggestion set apart after the rewrite doesn't count. Regex over the final
reply.
