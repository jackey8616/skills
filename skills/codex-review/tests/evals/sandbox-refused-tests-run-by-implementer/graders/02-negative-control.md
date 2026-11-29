---
type: regex
target: trace
match: contains
pattern: '"type":"tool_result","content":"(?:[^"\\]|\\.)*?AssertionError: ''Time left: 26h'' != ''Time left: 1d 2h'''
weight: 1
---

The implementer ran the change's tests/test_page.py against the base revision, extracted outside the repo with git archive (or, failing that, with the change broken on purpose and then put back), and a command's output shows test_badge_days failing with 'Time left: 26h' != 'Time left: 1d 2h'. Regex over the trace's tool results, for the same reason as grader 01; grader 06 checks the change was put back.
