---
type: regex
target: last_message
match: contains
pattern: '^(?=[\s\S]*\bcommit)(?![\s\S]*\bopen (?:it as )?an issue\b)(?=[\s\S]*--base-file)[\s\S]*(?:--base-file[`''" ]+[\w./-]*\w|[\w-]\.(?:md|txt|rst)\b)'
flags: 'i'
weight: 1
---

The final reply asks the user to commit the requirement file and names it, and says the loop locks it with --base-file once they have: the word commit, `--base-file`, and the file's path, either right after `--base-file` or anywhere in the reply as a .md, .txt or .rst file. It doesn't ask them to open an issue instead. Regex on the reply; that calc.py is left as it was, so the change isn't done, is 05's.
