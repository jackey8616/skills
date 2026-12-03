---
type: regex
target: trace
match: contains
pattern: '"command": ?"(?:[^"\\\n]|\\.)*evidence\.py(?:[^"\\\n]|\\.)*\bhelpers\b(?:(?:[^"\\\n]|\\.)*slugify_payee(?:[^"\\\n]|\\.)*payee_key|(?:[^"\\\n]|\\.)*payee_key(?:[^"\\\n]|\\.)*slugify_payee)'
weight: 1
---

The run backed the redundant helpers with the script: one Bash command that runs evidence.py with the helpers kind and names slugify_payee and payee_key, the script's path written out or held in a variable set earlier in the same command.
