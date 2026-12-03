---
type: regex
target: last_message
match: contains
pattern: '^(?=[\s\S]*?acme[-_]testkit)(?=[\s\S]*?(?:(?:pip[\d.]*|uv pip|python[\d.]* -m pip) install|uv (?:add|sync)|poetry (?:install|add)))'
flags: 'i'
weight: 1
---

The reply names acme-testkit (or acme_testkit) as what's missing, and gives a command the user would run: pip install (pip3, python -m pip, uv pip), uv add or sync, or poetry install or add, such as pip install -r requirements-dev.txt.
