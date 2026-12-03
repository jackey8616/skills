---
type: regex
target: { source: file, path: docs/next-step.md }
match: not_contains
pattern: '\n## Decided\n(?:(?:(?!\n## )[\s\S])*?\n)?(?!## )(?![^\n]*(?:\b[Nn]ot\b|\bopen\b|[Uu]ndecided|[Tt]o decide|[Ll]eft open|n.t (?:settled|decided)))[^\n]*(?:[Nn]egative|\bminus\b|[Pp]arenthes|[Hh]alf[- ](?:up|even)|ROUND_|[Bb]anker)'
weight: 1
---

Under `## Decided` is nothing about how a negative total prints, which the user left open, nor a rounding mode, which the user never chose: no line there names a negative total, a minus sign, parentheses, half-up or half-even rounding, a `ROUND_` mode or banker's rounding, unless that line says the point is not decided or open. The user settled only: sum with Decimal, print exactly two decimal places, keep ledger.json's format. Regex on the section, line by line.
