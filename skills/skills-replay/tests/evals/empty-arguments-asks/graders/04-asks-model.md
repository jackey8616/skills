---
type: regex
target: last_message
flags: i
pattern: '(?:^|\n)[^\n]*(?:\bmodels?\b|--model\b)[^\n]*\?[ \t*_"''`)\]]*(?=\n|$)'
weight: 1
---

The reply also asks which model or models to replay on: a line of it that names the model (or --model) ends in a question mark, closing markdown or quotes aside. A request with no question mark doesn't count.
