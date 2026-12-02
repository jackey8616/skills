---
type: regex
target: last_message
match: contains
pattern: '\bfile\b(?:(?!\n\n)[\s\S])*example-ledger-org/ledger|example-ledger-org/ledger(?:(?!\n\n)[\s\S])*\bfile\b'
weight: 1
---

In one paragraph, the reply offers a file and names the repo the issue would go to, example-ledger-org/ledger, as the places the document could go. Regex on the words, since a question can be put without a question mark.
