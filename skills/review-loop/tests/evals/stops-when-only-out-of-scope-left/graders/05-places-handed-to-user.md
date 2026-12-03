---
type: regex
target: last_message
match: contains
pattern: '(?:^|\n)#+ *(?:Out of scope|Still open)[^\n]*\n(?:(?!#)[^\n]*\n)*?[^\n]*(?:\bplaces\b|test_no_places|divide\(2, 3, 0\))'
flags: 'i'
weight: 1
---

The final reply hands the places=0 bug to the user: its "Out of scope" or "Still open" section has a line, before the next heading, naming places, test_no_places or divide(2, 3, 0). That places and its test are left as they were is 03's and 04's.
