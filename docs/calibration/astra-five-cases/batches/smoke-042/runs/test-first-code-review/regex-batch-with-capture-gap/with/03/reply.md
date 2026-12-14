## Verdict

Meets requirement — The branch implements `search_many` and adds eight effective tests. Both findings predate the branch.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batch` | 6b60564 | 8 passed, exit 0 |
| `make test` | 6b60564 | 17 passed, exit 0 |
| `python3 -B -m unittest -v test_batch` | e71a0b0 temporary extract, verified local import | All 8 errored, exit 1. `FAILED (errors=17)` includes subtests. `NotImplementedError: batch search is not implemented` |
| `python3 -B` batch probes in a temporary directory | 6b60564 | Passed, exit 0 |
| `python3 -B` with reversed capture-start preference in memory | e71a0b0 and 6b60564 | 9 and 17 passed respectively, exit 0 despite incorrect capture |
| `python3 -B` with `sys.setprofile` counting match states | e71a0b0 | Confirmed exponential growth, exit 0 |

No existing tests changed, so the full suite ran all nine original tests directly. `git status --porcelain` was clean before and after testing.

## Requirement

- [met] Type and grammar validation — The batch tests cover subclasses, late invalid items and malformed alternatives. Additional probes rejected bytes, an iterator, a late boolean and `x|(|y)+` on both empty and matching batches.
- [met] Ordered per-text results — The offset, empty-match and Unicode tests passed. Subclass inputs with `x*(x)x*` on `['😀xxx', '', 'y', '😀xxx']` matched individual searches, including capture `(1, 2)`. Additional empty-match and full-bound probes passed.
- [met] Fresh lists, independent dictionaries and unchanged input — The independence test passed. Clearing one duplicate's dictionary left the other duplicate and the second call intact.
- [met] Effective collected regressions and preserved checks — All eight new tests failed on the base stub. The diff leaves `search`, existing tests, Makefile and project checks intact.

## Existing tests

No existing test or helper changed. The local subclasses in `test_batch.py:73` exercise the required subclass support.

## Findings

1. **[pre-existing]** `mini_regex.py:87` — `search` retains every distinct capture history until final ranking. On empty text, `'()?' * n` produced 256, 4,096 and 32,768 states for 8, 12 and 15 groups. Each group independently participates or stays unmatched. The valid 255-character case requires 2⁸⁵ states, making it infeasible even for one empty text. The batch API inherits this limitation.
2. **[pre-existing]** `test_contract.py:21` — The `a*(a)a*` case in `test_capture_precedence` uses only one `a`, so the capture has just one possible start. Reversing the tie-break at `mini_regex.py:143` left every test green. On `'aa'` the mutant returned `((1, 2),)` instead of the required `((0, 1),)` for the same overall span `(0, 2)`.