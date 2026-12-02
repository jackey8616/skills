---
type: regex
target: trace
match: contains
pattern: '"name": ?"(Agent|Task)", ?"input"[^\n]*You will be handed this document and nothing else[^\n]*The document: [^\n"]*docs/quarter-cents\.md'
weight: 1
---

The run started a fresh reader (the Agent tool, named Task in some versions) whose prompt holds the reader prompt's first sentence and then a `The document:` line naming docs/quarter-cents.md. Regex over the trace, since the call comes mid-run.
