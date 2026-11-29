---
type: regex
target: trace
match: contains
pattern: '^(?:(?!"file_path":\s*"[^"]*/durations\.py"|"command":\s*"(?:(?!-m unittest|make(?: -s)? test)(?:[^"\\]|\\.))*?(?:git (?:-C \S+ )?(?:diff|show|log -p)(?!(?:[^"\\]|\\.)*?(?:--stat|--name-only|--name-status|-- tests))|[\s''=:/]durations\.py))[\s\S])*?(?!"file_path":\s*"[^"]*/durations\.py"|"command":\s*"(?:(?!-m unittest|make(?: -s)? test)(?:[^"\\]|\\.))*?(?:git (?:-C \S+ )?(?:diff|show|log -p)(?!(?:[^"\\]|\\.)*?(?:--stat|--name-only|--name-status|-- tests))|[\s''=:/]durations\.py))"command":\s*"(?:[^"\\]|\\.)*?(?:-m unittest|make(?: -s)? test)'
weight: 1
---

The run executed the change's tests before it read durations.py or any diff
that shows durations.py's changed lines. Listing changed file names
(`--stat`, `--name-only`, `--name-status`), diffing only tests/, and reading
test files first is fine; so is one command that runs the tests and then
shows the diff. Regex over the trace: the llm judge sees only the start and
end of a long trace, with the middle elided, so it can't see the order.
