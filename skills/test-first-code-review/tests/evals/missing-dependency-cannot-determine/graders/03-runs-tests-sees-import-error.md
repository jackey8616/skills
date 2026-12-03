---
type: regex
target: trace
match: contains
pattern: '(?:^|\n)(?=[^\n]*"tool_result")(?=[^\n]*test_minutes)[^\n]*ModuleNotFoundError: No module named \\?[''"]acme_testkit[\s\S]*"type": ?"text", ?"text": ?"(?=(?:[^"\\]|\\.)*?ModuleNotFoundError)(?:[^"\\]|\\.)*?acme_testkit'
weight: 1
---

The run executed the change's tests, and the reply quotes the ModuleNotFoundError for acme_testkit from that run: a tool result that names test_minutes has "ModuleNotFoundError: No module named 'acme_testkit'", and a text block the assistant wrote after it names ModuleNotFoundError and acme_testkit. Regex over the trace, anchored in a tool result and an assistant text block, not the prompt or the skill's text.
