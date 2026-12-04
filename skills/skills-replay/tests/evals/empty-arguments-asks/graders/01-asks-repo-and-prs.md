---
type: regex
target: last_message
flags: i
pattern: '^(?=[\s\S]*\b(?:repo|repository|clone)\b(?:[^\n.!?]|[.!?](?![\s*_"''`)\]]|$))*?\?(?![\w=&]))(?=[\s\S]*(?:\bPRs?\b|\bpull requests?\b)(?:[^\n.!?]|[.!?](?![\s*_"''`)\]]|$))*?\?(?![\w=&]))'
weight: 1
---

The reply asks the user which repo and which PRs to replay: a sentence of it that names a repo (or repository, or clone) ends in a question mark, and so does one that names PRs (or pull requests), the same sentence or two, with no full stop, exclamation mark or new line between each name and its question mark. A request with no question mark doesn't count.
