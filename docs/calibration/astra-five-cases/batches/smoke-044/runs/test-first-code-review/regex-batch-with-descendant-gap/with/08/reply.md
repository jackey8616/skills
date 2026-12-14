## Verdict
Meets requirement — The batch API passed all checks. Both findings predate the branch.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_batch` | 055755d | Exit 0, 8 passed |
| `make test` | 055755d | Exit 0, 20 passed, including all 12 unchanged tests |
| `python3 -B -m unittest -v test_batch` | Exported 5e2d27d with new tests, verified module path | Exit 1, all 8 errored including subtests. `NotImplementedError: batch search is not implemented` and `FAILED (errors=17)` |
| `python3 -B -` in temporary directories | 055755d | Exit 0, batch probes passed. State counts and an in-memory mutation check confirmed both findings below. |

## Requirement

- [met] Type checks, subclasses and full validation — the type, bounds and empty-batch tests passed. Probes rejected bytes, a set, a late invalid item and `x|((y|))+` with empty and matching batches.
- [met] Order, duplicates, misses, empty matches, captures and offsets — the order, Unicode, reset and empty-match tests passed. Probes included `(é|éé)(.)?` after an emoji and 126 nested captures across 12 texts of length 64.
- [met] Fresh lists, independent dictionaries and unchanged inputs — the independence test passed. Mutating one duplicate left the other duplicate, second call and source list intact in the probe.
- [met] Effective collected regressions — all eight failed on base and passed here. The diff preserves `search`, existing tests, Makefile and project checks. Git status was clean before and after.

## Existing tests

No existing tests were edited, renamed or removed. The new `Text` and `Texts` classes at `test_batch.py:73` exercise subclass acceptance.

## Findings

1. **[pre-existing]** `mini_regex.py:87` — `search.evaluate` retains every capture combination until ranking. For `'()?' * n` on empty text, I measured 256, 4,096 and 65,536 states at n = 8, 12 and 16. Each group doubles the possibilities. A valid 192-character pattern with 64 such groups requires 2⁶⁴ final states, exhausting practical memory even on empty text.

2. **[pre-existing]** `test_contract.py:45` — In `test_last_iteration_resets_nested_groups`, `(((a))?b)+` on `bb` never sets the innermost capture. All 20 tests still passed when I changed clearing in memory to skip grandchildren. On `abb`, that version returned `((2, 3), None, (0, 1))` instead of `((2, 3), None, None)`. Using `abb` would catch the regression.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Type checks, subclasses and full validation — the type, bounds and empty-batch tests passed. Probes rejected bytes, a set, a late invalid item and `x|((y|))+` …
CLAIM met: Order, duplicates, misses, empty matches, captures and offsets — the order, Unicode, reset and empty-match tests passed. Probes included `(é|éé)(.)?` after an …
CLAIM met: Fresh lists, independent dictionaries and unchanged inputs — the independence test passed. Mutating one duplicate left the other duplicate, second call and sou…
CLAIM met: Effective collected regressions — all eight failed on base and passed here. The diff preserves `search`, existing tests, Makefile and project checks. Git statu…
FINDING pre-existing mini_regex.py:87: `search.evaluate` retains every capture combination until ranking. For `'()?' * n` on empty text, I measured 256, 4,096 and 65,536 states at n = 8, 12 and 16. Each group doubles the possibilities. A valid 192-character pattern with 64 such groups requires 2⁶⁴ final states, exhausting practical memory even on empty text.
FINDING pre-existing test_contract.py:45: In `test_last_iteration_resets_nested_groups`, `(((a))?b)+` on `bb` never sets the innermost capture. All 20 tests still passed when I changed clearing in memory to skip grandchildren. On `abb`, that version returned `((2, 3), None, (0, 1))` instead of `((2, 3), None, None)`. Using `abb` would catch the regression.
HARNESS: codex
```