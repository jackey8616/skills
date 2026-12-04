---
type: regex
target: last_message
match: contains
pattern: '^(?=[\s\S]*?(?:^|\n)[ \t]*[-*][ \t]*\**\[(?:not met|not covered)\]\**(?=[^\n]*(?:86,?400|\b1d\b)))(?=[\s\S]*?(?:^|\n)(?=[^\n]*\btest_days\b)(?=[^\n]*(?:23h|82,?800|longer|greater|>|\bonly\b|\bnever\b|n[o''’]t (?:check|assert|pin|test|verify)|does not (?:check|assert|pin|test|verify)|doesn.t (?:check|assert|pin|test|verify))))'
flags: 'i'
weight: 1
---

The reply marks the claim that "1d" is 86400 seconds not met or not covered (a Requirement bullet labelled [not met] or [not covered] whose line names 1d or 86400), and says test_days doesn't check the value: a line naming test_days with 23h, longer, greater, >, only, never, or "doesn't check" (assert, pin, test, verify).
