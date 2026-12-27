---
type: regex
target: { source: file, path: docs/import.sketch.js }
match: contains
pattern: '^(?=[\s\S]*fetch\.py)(?=[\s\S]*clean\.py)(?=[\s\S]*load\.py)(?=[\s\S]*summarize\.py)(?=[\s\S]*cron)(?=[\s\S]*dashboard)'
flags: 'i'
weight: 1
---

The layout script names each step import.sh runs, fetch.py, clean.py, load.py and summarize.py, and both ends the user named, cron and the dashboard.
