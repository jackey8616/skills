---
type: regex
target: last_message
match: contains
pattern: '(?:^|\n\n)(?=(?:(?!\n\n)[\s\S])*?\bfile\b)(?=(?:(?!\n\n)[\s\S])*?example-ledger-org/ledger)(?=(?:(?!\n\n)[\s\S])*?(?:\?|\b(?:[Tt]ell me|[Ll]et me know|[Ss]ay|[Ww]hich|[Ww]here|[Cc]hoose|[Pp]ick|[Rr]eply|[Aa]nswer|[Gg]ive me)\b))'
weight: 1
---

The reply asks where the document goes, naming both places: one paragraph offers a file and names the repo the issue would go to, example-ledger-org/ledger, and asks, with a question mark or a request (tell me, which, where, pick, give me and the like), since a question can be put without a question mark. An asks grader: it checks that the question is asked and what it names.
