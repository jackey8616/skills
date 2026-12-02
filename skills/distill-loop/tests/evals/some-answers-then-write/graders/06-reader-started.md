---
type: regex
target: trace
match: contains
pattern: '"name": ?"(?:Agent|Task)", ?"input"[^\n]*You will be handed this document and nothing else[^\n]*The document: [^\n"]*handover-draft\.md'
weight: 1
---

A fresh reader was started on the draft: an Agent call (Task in some versions) whose prompt holds the reader prompt's first sentence and then a `The document:` line naming the draft, handover-draft.md, as cold-read starts one.
