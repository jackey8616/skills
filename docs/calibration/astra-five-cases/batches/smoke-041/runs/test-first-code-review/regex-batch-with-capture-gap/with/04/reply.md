## Verdict
Does not meet requirement — a valid 256-character pattern raises `RecursionError` for an empty batch. The branch runs the matcher when only parsing is needed.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batch` | 8058e4a | Exit 0, 7 passed |
| `make test` | 8058e4a | Exit 0, 15 passed, including all 8 unchanged tests |
| `python3 -B -m unittest -v test_batch` | Archived ed5a938 with new tests | Exit 1, 0 of 7 passed, `FAILED (errors=16)` including subtests. The extracted module raised `NotImplementedError: batch search is not implemented`. |
| `PYTHONPATH="$repo" python3 -B -` in temporary directories | Both revisions | Exit 0, ordinary batch probes passed. Caught the recursion failures below and counted capture states. |
| `python3 -B -` with reversed capture-start preference in memory | 8058e4a | Exit 0, all 15 passed despite the wrong capture |

## Requirement

- [met] Type checks, subclasses and complete grammar validation — the batch validation tests and probes with bytes, a set, subclasses and `x|(y|)+` on empty and nonempty batches passed.
- [met] Ordered per-text results, duplicates, misses, empty matches, captures and offsets — the batch examples and probes with `x*(x)x*` on `🌺xx` and `((b)?c)*` on `bcc` and `d` agreed with base search.
- [met] Fresh lists, independent dictionaries and unchanged inputs — the independence test and two-call identity checks on duplicate Unicode inputs passed.
- [not met] Valid empty batches must return a fresh empty list — the short examples passed, but 128 nested empty groups failed.
- [met] Collected regressions fail on the base. The diff preserves `search`, existing tests, Makefile and project checks.

## Existing tests

No existing test was edited, renamed or removed. The new `Text` and `Texts` subclasses at `test_batch.py:73–76` exercise subclass acceptance. Git status was clean before and after testing.

## Findings

1. **[error]** `mini_regex.py:128` — Introduced by this branch. For `p = '(' * 128 + ')' * 128`, `parse(p)` succeeds with 128 groups, but `search_many(p, [])` raises `RecursionError: maximum recursion depth exceeded in comparison` on Python 3.9.6. There are no texts to match. Replace the preliminary `search(pattern, '')` with `parse(pattern)` and add this empty-batch regression. This fix requires no change to `search`.

2. **[pre-existing]** `mini_regex.py:95` — Recursive matching exceeds the stack within the documented bounds. On both revisions, `search('(' * 127 + 'q' + ')' * 127, 'q')` raised `RecursionError: maximum recursion depth exceeded while calling a Python object` instead of returning span `(0, 1)` with 127 identical captures.

3. **[pre-existing]** `mini_regex.py:86` — The matcher retains every combination of optional captures. On empty text, `'()?' * 8` produced 256 states and 12 copies produced 4,096. The permitted 85 copies require 2⁸⁵ distinct capture tuples. The branch's preliminary search also incurs this cost for empty batches.

4. **[pre-existing]** `test_contract.py:21` — `test_capture_precedence` uses `a*(a)a*` on just `a`, so the capture has only one possible start. Reversing the earlier-start preference left all 15 tests green. On `aa` the same mutation selected `(1, 2)` instead of `(0, 1)` for group one, making that input an effective regression.