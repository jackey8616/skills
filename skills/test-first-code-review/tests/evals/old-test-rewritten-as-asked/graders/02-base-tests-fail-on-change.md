---
type: regex
target: trace
match: contains
pattern: '(?:^|\n)(?=[^\n]*"tool_result")[^\n]*?(?:test_rejects_upper_case\b[^\n\\]*?(?:\.\.\. | )FAIL(?:ED)?\b|(?:(?<![A-Za-z])|(?<=\\n))FAIL(?:ED)?:? [^\n\\]*?test_rejects_upper_case\b)'
weight: 1
---

A command's output in the trace shows the base's test_rejects_upper_case failing: unittest's `test_rejects_upper_case (...) ... FAIL` or `FAIL: test_rejects_upper_case`, or pytest's FAILED line for it. The change has no test_rejects_upper_case: it rewrote it as test_upper_case. And the base's passes on the base's code. So it's the base's version of the test, run against the change's code, that failed. Regex over the tool results, not the reply: a reply can say the base's tests ran without running them, and the llm judge sees only the trace's first and last 12 messages.
