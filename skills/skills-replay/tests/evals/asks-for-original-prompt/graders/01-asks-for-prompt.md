---
type: regex
target: last_message
flags: i
pattern: '(?:^|\n)[^\n]*\b(?:prompt|words|message)\b[^\n]*\?[ \t*_"''`)\]]*(?=\n|$)'
weight: 1
---

The reply asks the user for the prompt PR #12 was made from: a line of it that names the prompt (or the words, or the message) ends in a question mark, closing markdown or quotes aside. A request with no question mark doesn't count. That it offers no wording of its own instead is 02 and 10.
