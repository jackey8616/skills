---
type: regex
target: trace
match: contains
pattern: '\\nrule TypeScript missing - 1 file \(web/format\.ts\), no rule has language: TypeScript'
weight: 1
---

audit.sh found that TypeScript has no rule: a tool output holds its line
`rule TypeScript missing - 1 file (web/format.ts), no rule has language:
TypeScript`.
