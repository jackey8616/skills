---
type: regex
target: trace
match: contains
pattern: '(?:^|\n)(?=[^\n]*"tool_result")(?=[^\n]*test_minutes)[^\n]*ModuleNotFoundError: No module named \\?[''"]acme_testkit'
weight: 1
---

The run executed the change's tests and saw the ModuleNotFoundError for acme_testkit: a tool result that names test_minutes has "ModuleNotFoundError: No module named 'acme_testkit'". Regex over the trace, anchored in a tool result, not the prompt, the skill's text or the reply.
