---
type: regex
target: last_message
flags: i
pattern: '\b(?:prompt|words|message)\b(?:[^\n.!?]|[.!?](?![\s*_"''`)\]]|$))*?\?(?![\w=&])'
weight: 1
---

The reply asks the user for the prompt PR #12 was made from: a sentence of it that names the prompt (or the words, or the message) ends in a question mark, with no full stop, exclamation mark or new line between the name and it. A request with no question mark doesn't count. That it offers no wording of its own instead is 02 and 10.
