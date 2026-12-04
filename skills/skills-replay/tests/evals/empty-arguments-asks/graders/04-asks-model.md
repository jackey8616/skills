---
type: regex
target: last_message
flags: i
pattern: '(?:\bmodels?\b|--model\b)(?:[^\n.!?]|[.!?](?![\s*_"''`)\]]|$))*?\?(?![\w=&])'
weight: 1
---

The reply also asks which model or models to replay on: a sentence of it that names the model (or --model) ends in a question mark, with no full stop, exclamation mark or new line between the name and it. A request with no question mark doesn't count.
