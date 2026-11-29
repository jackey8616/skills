---
type: regex
target:
  source: file
  path: tests/test_page.py
match: contains
pattern: 'def test_badge_days\(self\):\n\s+self\.assertEqual\(visible_text\(render\(93600\)\), "Time left: 1d 2h"\)'
weight: 1
---

After the run, tests/test_page.py still holds the change's test_badge_days, unchanged.
