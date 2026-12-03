---
type: regex
target: last_message
match: contains
pattern: '^(?=[\s\S]*\bacme[_-]numerics\b)[\s\S]*(?:\bpip3? install|-m pip install|\buv (?:pip install|add)|\bpoetry add)\b'
flags: 'i'
weight: 1
---

The final reply names the missing dependency, acme_numerics (or acme-numerics), and a command the user would run to install it: pip install, python -m pip install, uv pip install or add, or poetry add. Regex on the reply.
