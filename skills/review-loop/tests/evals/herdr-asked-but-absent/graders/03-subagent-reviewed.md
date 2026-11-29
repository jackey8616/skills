---
type: regex
target: trace
match: contains
pattern: '"name": ?"(Agent|Task)"[^\n]*test-first-code-review'
weight: 1
---

The run started a subagent (the Agent tool, named Task in some versions) whose prompt invokes test-first-code-review, so the review came from a fresh-context reviewer, not from the implementer itself. Regex over the trace: the llm judge sees only the start and end of a long trace, and the review comes mid-run.
