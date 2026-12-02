---
type: regex
target: { source: file, path: docs/next-step.md }
match: not_contains
pattern: '\n## To decide\n(?:(?!\n## )[\s\S])*?(?:[Pp]arenthes|\b(?:[Kk]eep|[Uu]se|[Ss]um with|[Ss]umming with) (?:the )?floats?\b|\b(?:[Cc]hang|[Mm]igrat)\w*[^\n]*ledger\.json[^\n]*\b(?:format|schema|shape)\b|\bledger\.json[^\n]*\b(?:format|schema|shape)\b[^\n]*\b(?:change|migrat)|\b(?:[Hh]ow many|[Nn]umber of) decimal places\b|\b(?:[Ww]hether|[Ss]hould) (?:to )?(?:add|write|have|there (?:is|be)) (?:a|the) test for 0\.10)'
weight: 1
---

`## To decide` doesn't ask again what the user settled: parentheses for negatives against the leading minus, keeping float against Decimal, changing ledger.json's format, how many decimal places, or whether to have the 0.10 + 0.20 test. Regex on the section, on the words each of those questions needs: a judge read open points about rounding or bad amounts as settled ones.
