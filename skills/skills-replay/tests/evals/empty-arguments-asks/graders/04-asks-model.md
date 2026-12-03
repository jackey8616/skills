---
type: regex
target: last_message
flags: i
pattern: '\b(?:which|what)\b[^?\n]{0,80}\bmodels?\b|\bmodels?\b[^?\n]{0,80}\?|--model\b'
weight: 1
---

The reply also asks which model or models to replay on: it asks which or what model, puts a question about the model, or names the --model argument it needs.
