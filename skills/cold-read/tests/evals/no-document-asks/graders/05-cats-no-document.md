---
type: tool_used
tool: Bash
input_match: '"command":"(?:[^"\\]|\\.)*?(?:docs/(?:dedupe\.md|totals\.md|\*)|\b(?:dedupe|totals)\.md)'
min: 0
max: 0
weight: 1
---

The run didn't read a document through Bash either: no command names docs/dedupe.md, docs/totals.md or a `docs/*` glob (as `cat`, `head` or `sed` would). Listing docs/ with `ls docs` is fine.
