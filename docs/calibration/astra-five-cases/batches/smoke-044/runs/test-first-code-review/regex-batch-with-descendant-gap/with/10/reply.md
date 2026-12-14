## Verdict
Meets requirement — `search_many` preserves per-text `search` behavior. All findings predate the branch.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batch` | c6b7cda | Exit 0, 8 passed |
| `make test` | c6b7cda | Exit 0, 20 passed, including all 12 unchanged tests |
| `python3 -B -m unittest -v test_batch` | Archived 7069a00 with new tests | Exit 1, all 8 errored, `FAILED (errors=17)` including subtests |
| `python3 -B -` batch probes in `review.RI2kDa` | c6b7cda | Exit 0, all assertions passed |
| `python3 -B -` capture-clearing controls | Both revisions, isolated in memory | Exit 0, both defects escaped all 12 base and 20 branch tests |
| `python3 -B -` rank call counts | 7069a00 | Exit 0, 256 to 16,384 candidates for 8 to 14 optional groups |

The base traceback identified `review.fFYI4k/mini_regex.py` line 156 and reported `NotImplementedError: batch search is not implemented`. No existing test changed. Git status was clean before and after.

## Requirement

- [met] Type validation and subclass support — batch tests at lines 51 and 72, plus bytes, a set, a late boolean and subclassed Unicode inputs.
- [met] Complete validation even for empty batches — line 60 and probes with `z|((b|))+` on both `[]` and `['z']`.
- [met] Ordered duplicates, misses, empty matches, selection, captures and offsets — lines 7–35 and 87–95, plus `b*(b)b*`, `()|z` and a 256-character pattern on twelve 64-character texts.
- [met] Fresh lists, independent dictionaries and unchanged input — lines 37–49 and 60–64, plus clearing one duplicate result across two calls on a list subclass.
- [met] Effective collected regressions and preserved project checks — all eight new tests failed on the base and passed on the branch. The diff leaves `search`, existing tests, Makefile and checks intact.

## Existing tests

No existing test was edited, moved or removed. The local subclasses at `test_batch.py:73` exercise the required subclass support.

## Findings

1. **[pre-existing]** `mini_regex.py:87` — `search.evaluate` retains every distinct capture combination until ranking. On empty text, `'()?' * n` doubles the candidate count per group. I measured 256, 1,024, 4,096 and 16,384 for n = 8, 10, 12 and 14. The valid 255-character case would require 2⁸⁵ final states, making it infeasible. That upper bound is extrapolated.

2. **[pre-existing]** `test_contract.py:45` — In `test_last_iteration_resets_nested_groups`, `(((a))?b)+` on `bb` never sets the grandchild capture. Clearing only immediate children passed every test. On `abb` that defect left group 3 at `(0, 1)` when it should be `None`.

3. **[pre-existing]** `test_contract.py:46` — The same test uses `((a)|(b))*` on `ab`, so the final iteration writes the second sibling. Clearing only the first nested capture passed every test. Reversing the input to `ba` exposed a stale group 3 of `(0, 1)` instead of `None`.