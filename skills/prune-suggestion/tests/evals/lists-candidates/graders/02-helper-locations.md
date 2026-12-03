---
type: regex
target: last_message
match: contains
pattern: '^(?=[\s\S]*ledger/text\.py:4(?!\d))(?=[\s\S]*ledger/export\.py:4(?!\d))'
weight: 1
---

The reply names the first line of each redundant helper's definition: slugify_payee as ledger/text.py:4 and payee_key as ledger/export.py:4.
