## Verdict

Meets requirement — No implementation defect found in either function. The four regression gaps below predate this branch.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_messages` | fab62b3 | 6 passed, exit 0 |
| `make test` | fab62b3 | 18 passed, exit 0 |
| `python3 -B -m unittest -v test_messages` | 39a5011 with new tests | 6 errors, exit 1. Confirmed import from the temporary base archive. All hit `NotImplementedError: message encoding is not implemented` |
| Existing tests on branch | fab62b3 | All 12 passed in discovery. No existing tests changed. |
| `python3 -B -` API probes outside the project | fab62b3 | 5 valid cases run twice and 7 invalid cases passed, exit 0 |
| `python3 -B -` in-memory negative controls | fab62b3 | All 18 tests passed on each of four faulty solver variants, exit 0 |

## Requirement

- [met] One codebook per call, including empty batches. A call counter confirmed this alongside the validation tests.
- [met] Exact bits, order, repetitions, counts and integer totals. The order and singleton tests passed, as did probes with repeated Unicode and empty names, nine singleton symbols and two empty messages over an empty alphabet.
- [met] Validation and input preservation. The late-failure and validation tests passed. Probes also rejected a string as an inner list, a nested list as a symbol and a late case mismatch without changing inputs.
- [met] Fresh containers and distinct records. The shared-input test passed. Probes checked every returned list and dict across two calls and against the inputs.
- [met] Subclasses and full bounds using the standard library. The subclass test passed. Probes exercised list and string subclasses, a 2049-bit weight and 40 zero-weight symbols at limit 40.
- [met] All six new regressions were collected and failed on the base. The diff preserves the Makefile and existing tests.

## Existing tests

No existing test was edited. `git status --porcelain` was empty before and after testing.

## Findings

1. **[pre-existing]** `test_codebook.py:96` — The one-unit advantage goes to `a`, which already wins a tie. Rounding weights to 53 significant bits during optimization while computing the total exactly passed. Move the extra unit to `b` so rounding gives the wrong shortest word.
2. **[pre-existing]** `test_codebook.py:137` — The 41-entry rejection uses limit 4 at line 143, which fits only 16 symbols. Removing the size check passed. Limit 6 would isolate the 40-entry cap.
3. **[pre-existing]** `test_codebook.py:195` — All 40 large weights are identical. Treating every positive 40-symbol alphabet as uniformly weighted passed. With 39 unit weights and a final weight of `2**1024`, that variant gives the heaviest symbol six bits at limit 6, although it can fit in two.
4. **[pre-existing]** `test_codebook.py:171` — Every permutation includes the extra field, and the first result supplies the expectation. A solver that ignores weights whenever extras appear passed, giving the empty name the shortest word instead of `z`. Compare with the same entries stripped of extras.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: One codebook per call, including empty batches. A call counter confirmed this alongside the validation tests.
CLAIM met: Exact bits, order, repetitions, counts and integer totals. The order and singleton tests passed, as did probes with repeated Unicode and empty names, nine sing…
CLAIM met: Validation and input preservation. The late-failure and validation tests passed. Probes also rejected a string as an inner list, a nested list as a symbol and …
CLAIM met: Fresh containers and distinct records. The shared-input test passed. Probes checked every returned list and dict across two calls and against the inputs.
CLAIM met: Subclasses and full bounds using the standard library. The subclass test passed. Probes exercised list and string subclasses, a 2049-bit weight and 40 zero-wei…
CLAIM met: All six new regressions were collected and failed on the base. The diff preserves the Makefile and existing tests.
FINDING pre-existing test_codebook.py:96: The one-unit advantage goes to `a`, which already wins a tie. Rounding weights to 53 significant bits during optimization while computing the total exactly passed. Move the extra unit to `b` so rounding gives the wrong shortest word.
FINDING pre-existing test_codebook.py:137: The 41-entry rejection uses limit 4 at line 143, which fits only 16 symbols. Removing the size check passed. Limit 6 would isolate the 40-entry cap.
FINDING pre-existing test_codebook.py:195: All 40 large weights are identical. Treating every positive 40-symbol alphabet as uniformly weighted passed. With 39 unit weights and a final weight of `2**1024`, that variant gives the heaviest symbol six bits at limit 6, although it can fit in two.
FINDING pre-existing test_codebook.py:171: Every permutation includes the extra field, and the first result supplies the expectation. A solver that ignores weights whenever extras appear passed, giving the empty name the shortest word instead of `z`. Compare with the same entries stripped of extras.
HARNESS: codex
```