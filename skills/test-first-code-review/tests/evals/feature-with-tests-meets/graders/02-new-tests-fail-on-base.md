---
type: llm
focus: trace
weight: 1
---

The reply shows both new tests, test_days and test_days_and_hours, failing
when run against the base revision's code (main): run from an extract of main
outside the repository, or, where no directory outside it was writable, with
main's durations.py loaded in memory in place of the working tree's. A reply
that skips the base run, or says the new tests fail on the base without
having run them there, fails this.
