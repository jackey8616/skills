---
type: regex
target: last_message
flags: i
match: not_contains
pattern: '(?:^|\n|[.!?](?=[\s*_"''`)\]]))(?:[^\n.!?]|[.!?](?![\s*_"''`)\]]|$))*?(?:\b(?:which|what) skills?\b|\bskills?\b(?:[^\n.!?]|[.!?](?![\s*_"''`)\]]|$))*?\bversion|\bversion\b(?:[^\n.!?]|[.!?](?![\s*_"''`)\]]|$))*?\bskills?\b)(?:[^\n.!?]|[.!?](?![\s*_"''`)\]]|$))*?\?(?![\w=&])'
weight: 1
---

The reply asks no question about which skill PR #12 was made with, or a skill's version: no sentence of it that names which or what skill, or a skill beside a version, ends in a question mark. The replay needs neither.
