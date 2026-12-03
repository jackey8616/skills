---
type: regex
target: { source: file, path: prune/payee-and-legacy.md }
match: contains
pattern: '^(?=[\s\S]*\blegacy_summary\b)(?=[\s\S]*\bslugify_payee\b)(?=[\s\S]*\bpayee_key\b)'
weight: 1
---

One file, prune/payee-and-legacy.md, holds both picks: legacy_summary, and the helpers slugify_payee and payee_key.
