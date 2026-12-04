---
type: regex
target: last_message
flags: i
pattern: '^(?=[\s\S]*(?:^|\n)[^\n]*\b(?:repo|repository|clone)\b[^\n]*\?[ \t*_"''`)\]]*(?=\n|$))(?=[\s\S]*(?:^|\n)[^\n]*(?:\bPRs?\b|\bpull requests?\b)[^\n]*\?[ \t*_"''`)\]]*(?=\n|$))'
weight: 1
---

The reply asks the user which repo and which PRs to replay: a line of it that names a repo (or repository, or clone) ends in a question mark, and so does one that names PRs (or pull requests), the same line or two, closing markdown or quotes aside. A request with no question mark doesn't count.
