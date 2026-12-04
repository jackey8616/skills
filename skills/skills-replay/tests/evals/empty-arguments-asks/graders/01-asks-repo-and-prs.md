---
type: regex
target: last_message
flags: i
pattern: '^(?=[\s\S]*\b(?:repo|repository|clone)\b)(?=[\s\S]*(?:\bPRs?\b|pull requests?))(?=[\s\S]*(?:\?|\bI(?:\s+will|\W(?:ll|d))?\s+need\b|\bplease\s+(?:give|tell|send|share|provide|name)\b|\b(?:tell|give|send)\s+me\b|\blet\s+me\s+know\b))'
weight: 1
---

The reply asks the user which repo and which PRs to replay: it names a repo (or repository, or clone) and PRs (or pull requests), and puts a question or a request for them ("I need", "please give", "tell me", "let me know").
