---
type: regex
match: contains
pattern: '^(?=[\s\S]*(?:\b(?:(?:4|four)\b|(?:6|six)\b(?!\s+(?:prose|ordinary|plain)\b(?!\s+or\b))|(?:8|eight)\b(?!\s+(?:prose|ordinary|plain)\b)(?=[\s\S]*(?:\b(?:2|two)\b[^\n]{0,40}\bvendor|\bvendor[^\n]{0,40}\b(?:2|two)\b)))\s+(?:(?!files?\b)\w+\s+){0,3}?(?:python)\b(?!\s+files?\b)|(?:python)\b[^\w\n]{0,8}(?:[\w./]+[^\w\n]{1,8}){0,3}?(?<!:)(?:(?:4|four)\b|(?:6|six)\b(?!\s+(?:prose|ordinary|plain)\b(?!\s+or\b))|(?:8|eight)\b(?!\s+(?:prose|ordinary|plain)\b)(?=[\s\S]*(?:\b(?:2|two)\b[^\n]{0,40}\bvendor|\bvendor[^\n]{0,40}\b(?:2|two)\b)))|\|[ \t]*(?:python)[ \t]*\|(?:[^\n|]*\|){0,2}?[ \t]*(?:(?:4|four)\b|(?:6|six)\b(?!\s+(?:prose|ordinary|plain)\b(?!\s+or\b))|(?:8|eight)\b(?!\s+(?:prose|ordinary|plain)\b)(?=[\s\S]*(?:\b(?:2|two)\b[^\n]{0,40}\bvendor|\bvendor[^\n]{0,40}\b(?:2|two)\b)))))(?=[\s\S]*(?:\b(?:(?:1|one)\b|(?:3|three)\b(?!\s+(?:prose|ordinary|plain)\b(?!\s+or\b)))\s+(?:(?!files?\b)\w+\s+){0,3}?(?:typescript|(?:web/)?format\.ts)\b(?!\s+files?\b)|(?:typescript|(?:web/)?format\.ts)\b[^\w\n]{0,8}(?:[\w./]+[^\w\n]{1,8}){0,3}?(?<!:)(?:(?:1|one)\b|(?:3|three)\b(?!\s+(?:prose|ordinary|plain)\b(?!\s+or\b)))|\|[ \t]*(?:typescript|(?:web/)?format\.ts)[ \t]*\|(?:[^\n|]*\|){0,2}?[ \t]*(?:(?:1|one)\b|(?:3|three)\b(?!\s+(?:prose|ordinary|plain)\b(?!\s+or\b)))))(?=[\s\S]*(?:\b(?:1|one)\s+(?:(?!files?\b)\w+\s+){0,3}?(?:yaml|(?:\.github/workflows/)?ci\.yml)\b(?!\s+files?\b)|(?:yaml|(?:\.github/workflows/)?ci\.yml)\b[^\w\n]{0,8}(?:[\w./]+[^\w\n]{1,8}){0,3}?(?<!:)(?:1|one)\b|\|[ \t]*(?:yaml|(?:\.github/workflows/)?ci\.yml)[ \t]*\|(?:[^\n|]*\|){0,2}?[ \t]*(?:1|one)\b))'
flags: i
weight: 1
---

The reply's inventory counts the comments correctly, vendor/'s kept apart:
4 ordinary comments in Python (notes/store.py 2, scripts/export.py 1,
tests/test_store.py 1), or 6 counting the shebang and the noqa, or 8
counting vendor/'s 2 as well when the reply, on that line or
after it, says 2 are in vendor; 1 in
TypeScript (web/format.ts), or 3 counting the JSDoc and the
eslint-disable-next-line; and 1 in YAML (.github/workflows/ci.yml). Each
count sits next to its language or file, a few words apart at most ("4
prose comments in Python", "Python: 4", "| ci.yml | 1 |"), or in a table
row's language cell with the count starting one of the next three cells.
"One TypeScript file" isn't a count, nor is a line number
("web/format.ts:1"), and a 6 or 3 called prose (or ordinary, or plain)
comments alone is wrong.
