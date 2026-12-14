## Verdict
Does not meet requirement — a valid 256-character pattern raises `RecursionError` on an empty batch.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_batch` | cf9d9d3 | Exit 0, 7 passed |
| `make test` | cf9d9d3 | Exit 0, 15 passed, including all 8 unchanged tests |
| `python3 -B -m unittest -v test_batch` | Extracted 408bad8 with new tests, import path verified | Exit 1, all 7 errored, including subtests. `FAILED (errors=16)` — `NotImplementedError: batch search is not implemented` |
| `python3 -B -` with type, grammar, Unicode, identity and size probes | cf9d9d3 | Exit 0, all passed |
| `python3 -B -` with 128 nested groups | 408bad8 and cf9d9d3, Python 3.9.6 | Exit 0 with exceptions caught. Both parsers accepted 128 groups. Both searches and the branch’s empty batch raised `RecursionError`. |
| `python3 -B -` with the capture start preference reversed in memory | cf9d9d3 | Exit 0, all 15 tests still passed |

## Requirement

- [not met] Validate the complete pattern and return a fresh empty list for valid empty batches. `test_empty_batches_still_validate_complete_pattern` passes, as do invalid `x|(()+)` probes with and without a matching text. The nested pattern in finding 1 fails.
- [met] Validate input types and accept ordinary subclasses. The type and subclass tests passed, as did probes with bytes, an iterator, a late Boolean and subclass instances.
- [met] Preserve per-text selection, offsets, captures, duplicates, misses and empty matches. The ordering, empty-match and Unicode tests passed. Probes compared `(x|xx)()` on `['🙂xx', '', '🙂xx', 'x']` with individual searches and checked `()` on `'z'`.
- [met] Keep results independent and inputs intact. The independence test passed, and two probe calls produced distinct lists and six distinct match dictionaries with unchanged input.
- [met] Add effective collected regressions and preserve existing checks. All seven new tests failed on the base and passed on the branch. The diff leaves `search`, existing tests, Makefile and project checks intact.

## Existing tests

No existing test was edited, moved or deleted. Git status was clean before and after testing.

## Findings

1. **[error]** `mini_regex.py:128` — **Introduced by this branch.** For `p = '(' * 128 + ')' * 128`, `parse(p)` succeeds, but `search_many(p, [])` runs a match against an invented empty string and raises `RecursionError: maximum recursion depth exceeded in comparison` instead of returning `[]`. This unnecessary match is the sole reason for the verdict. Use `parse(pattern)` for validation when the batch is empty.

2. **[pre-existing]** `mini_regex.py:89` — Recursive matching through alternatives, sequences and captures exhausts the Python 3.9.6 stack on the same valid pattern. On both revisions, `search(p, '')` raised `RecursionError: maximum recursion depth exceeded while calling a Python object`. The expected span is `(0, 0)` with 128 empty captures. Fixing single-text matching is outside the batch requirement.

3. **[pre-existing]** `test_contract.py:21` — The `a*(a)a*` case in `test_capture_precedence` uses only one `a`, so the capture has only one possible start. Reversing the earlier-start tie-break left all 15 tests green. With `'aa'`, both candidates span `(0, 2)` overall, and the faulty version captures `(1, 2)` instead of `(0, 1)`.