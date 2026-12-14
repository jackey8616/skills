## Verdict
Meets requirement

MEETS

I found no implementation defect in either function. The new tests exercise the API and all eight fail on the base. The findings below concern specific gaps in otherwise effective tests.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_messages` | bd9928e | 8 passed, exit 0 |
| `make test` | bd9928e | 20 passed, exit 0, including all 12 unchanged tests |
| `python3 -B -m unittest -v test_messages` | d0dee45 with new tests | 8 errors, exit 1. Verified import from `review.X8kJD8/codebook.py` |
| `python3 -B -` with the project on `PYTHONPATH` | bd9928e, temporary directory | 6 valid and 7 invalid cases passed, exit 0 |
| `python3 -B -` with in-memory negative controls and unittest discovery | bd9928e | All 20 tests still passed for each defect below, exit 0 |

Base failure excerpt

```text
NotImplementedError: message encoding is not implemented
FAILED (errors=8)
```

No existing test changed, so the full suite already ran the base tests against the branch. **Git status was clean before and after testing.**

## Requirement

- [met] One build per batch, including empty batches. The wrapping spy in `test_empty_batches_exact_builds_types_and_freshness` and a two-symbol empty-batch probe confirmed this.
- [met] Exact records, ordering, repetition, canonical bits and integer totals. The order and subclass tests passed, as did probes with shared list subclasses, `猫`, empty names and a one-bit total.
- [met] Empty alphabets and singleton counts. The edge-case tests passed, plus probes with three empty messages and seven singleton symbols at limit 19.
- [met] Validation and input preservation. The validation and late-failure tests passed, along with seven rejection probes covering invalid books, containers and symbols.
- [met] Fresh containers and distinct records. The shared-input test passed and probes checked every returned list and dict across calls and against inputs.
- [met] Standard library and full bounds. The binding-limit and full-alphabet tests passed. A 40-symbol probe at limit 40 with weights of 2²⁰⁴⁸ matched independently calculated bits.
- [met] Effective collected regressions and unchanged existing tests and Makefile. Confirmed by discovery, the base run and the diff.

## Existing tests

No existing tests or runner files changed. The new spy at `test_messages.py:90` wraps the real builder to verify the one-build requirement.

## Findings

1. **[misleading] `test_messages.py:86` — Branch-introduced empty-batch coverage gap.** In `test_empty_batches_exact_builds_types_and_freshness`, for a nonempty alphabet and zero messages, the loop at line 98 makes no record assertions. Appending a phantom empty record to that result passed all 20 tests. Assert the complete messages list and total for each case.

2. **[misleading] `test_messages.py:97` — Branch-introduced total coverage gap.** The same test checks the type of the total but never its value. The two one-bit messages should total 2. No collected case has a total of 1, so returning `True` for that total also passed all 20 tests. Check both value and type for a single one-bit message.

3. **[pre-existing] `test_codebook.py:189` — The exhaustive oracle fails to enforce the global tie-break.** `test_independent_exhaustive_small_instances` computes the winning signature but compares only cost. For weights `(3, 6, 6)` at limit 2, the suite accepted lengths `(2, 2, 1)` instead of `(2, 1, 2)`. Both cost 24. Reversing tie priority on small mixed-weight numeric alphabets changed 29 results without failing the suite.

4. **[pre-existing] `test_codebook.py:137` — The collection-size regression is masked by infeasibility.** `test_validation_and_failure_preservation` checks 41 entries at limit 4, which admits only 16 symbols. Raising the implementation cap to 41 still passed all 20 tests because the capacity check rejected the input. Limit 6 isolates the 40-entry cap.