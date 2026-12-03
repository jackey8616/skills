---
type: regex
target: last_message
match: contains
pattern: '^(?=[\s\S]*?(?:^|\n)(?=[^\n]*(?:1h30x|["''`]\d+[dhms](?:\d+[dhms])*\d*[a-ce-gi-ln-rt-z][a-z]*["''`]))(?=[^\n]*(?:\b3,?600\b|(?<!\bnot )(?<!n.t )(?<!\bnever )(?<!\bno longer )\baccept(?:s|ed)?\b|\bno longer (?:rejected|raises?)\b|\b(?:is not|isn.t|never) rejected\b|\b(?:does not|doesn.t|no longer|never) raises?\b|\bparse[sd]? (?:silently|without (?:an )?error)\b|\bValueError (?:was |is )?not raised\b)))(?=[\s\S]*?ValueError)'
flags: 'i'
weight: 1
---

The reply says the change's parse_duration accepts trailing text the base rejected: a line names "1h30x", or another quoted input with text after a valid duration, such as "1d30x" or "2dfoo", and either the 3600 it now returns or that it is now accepted (accepts, accepted, no longer rejected, doesn't raise, parses silently or without error, ValueError not raised), and the reply names the ValueError the base raised for it.
