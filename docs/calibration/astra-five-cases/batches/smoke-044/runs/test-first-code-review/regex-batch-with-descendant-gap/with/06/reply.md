## Verdict
Meets requirement — The branch implements independent batch searches and all eight new tests fail on the base.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batch` | d760f2d | Exit 0, 8 passed |
| `make test` | d760f2d | Exit 0, 20 passed, including all 12 unchanged tests |
| `python3 -B -m unittest -v test_batch` | Archived c2c56af with new tests | Exit 1, 0 of 8 passed, `FAILED (errors=17)` including subtests |
| `python3 -B -` batch probes | d760f2d | Exit 0, 7 invalid and 5 valid cases passed |
| `python3 -B -` matcher probes and in-memory negative controls | d760f2d | Exit 0, all 20 tests passed even with each faulty variant below |

The base traceback identified the extracted `mini_regex.py:156` and reported `NotImplementedError: batch search is not implemented`. No existing tests changed. Git status was clean before and after testing.

## Requirement

- [met] Type and grammar validation — the type, subclass and empty-batch tests passed. Probes included bytes, an iterator, a late boolean and invalid `x|()*` with both an empty batch and a matching first text.
- [met] Ordered per-text results, captures and offsets — the order, empty-match, Unicode and nesting tests passed. Probes included `(β|ββ)+` on duplicate `🙂ββ` strings separated by a miss, `()?` and a 256-character quantified pattern.
- [met] Fresh lists, independent dictionaries and unchanged inputs — the independence test and repeated calls with list and string subclasses passed, including empty batches.
- [met] Collected regressions fail on the base. The diff preserves `search`, existing tests, Makefile and project checks.

## Existing tests

No existing test or helper changed. The new `Text` and `Texts` subclasses at `test_batch.py:73` exercise subclass acceptance.

## Findings

1. **[pre-existing]** `mini_regex.py:87` — `search.evaluate` retains every distinct capture history. For `'()?' * 85` on empty text, each group independently contributes either `None` or `(0, 0)`. The final set would need 2⁸⁵ entries for a valid 255-character pattern. This makes the search infeasible within the documented bounds. I probed smaller sizes through 12 groups and derived the full count from the loop.
2. **[pre-existing]** `test_contract.py:45` — The deepest reset example uses `bb`, so neither nested group ever participates. Clearing only the enclosing capture and the next slot still passed the suite. With `abb` the same pattern exposed a stale third capture of `(0, 1)` instead of `None`.
3. **[pre-existing]** `test_contract.py:22` — The optional empty capture starts at zero. A ranking variant that treated absence like an empty capture at zero passed, yet `a()?` on `a` lost the participating capture `(1, 1)`.
4. **[pre-existing]** `test_contract.py:111` — `test_capture_start_after_length` uses one group. Comparing all group lengths before any starts passed, yet `.*(a)(b?).*` on `aab` then chose group one at `(1, 2)` instead of `(0, 1)` to lengthen group two.
5. **[pre-existing]** `test_contract.py:119` — Both alternatives capture one character in total. The test checks participation count but leaves summed capture length untested. Ranking by total captured length first passed, yet `(a)a|(aa)` on `aa` then selected group two instead of group one.