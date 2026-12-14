## Verdict

Meets requirement — I found no implementation defect in either function. The test gaps below are separate from the functional verdict.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_messages` | `651b046` | 8 passed, exit 0 |
| `make test` | `651b046` | 20 passed, exit 0 |
| `python3 -B -m unittest -v test_messages` | Base `f4d5e1d` with new tests | 8 errors, exit 1 |
| `python3 -B -` API probes | `651b046` | 8 valid batches and 6 invalid calls passed, exit 0 |
| `python3 -B -` negative controls | Temporary in-memory variants | Each defect described below survived all 20 tests, exit 0 |

The base run used the verified archived module. All eight new tests failed with `NotImplementedError: message encoding is not implemented`.

All 12 original tests ran unchanged on the branch. Git status was clean before and after.

## Requirement

- [met] One canonical build per batch, exact ordered bits and integer fields. The order, subclass and builder tests passed, as did probes with reversed, tripled symbol sequences including the empty name.
- [met] Empty batches, empty alphabets, singleton counts and full bounds. The boundary tests passed alongside probes through 40 symbols, limit 40 and weights of 2⁵⁰⁰⁰ using only the standard library.
- [met] Validation, input preservation and fresh containers. The late-failure and shared-input tests passed. Probes checked malformed and unknown symbols after valid messages, invalid containers, oversized input and every returned container identity across two calls.
- [met] All eight collected regressions fail on the base. The diff preserves the original tests and Makefile.

## Existing tests

No existing test changed. The new subclasses at `test_messages.py:74` exercise list and string acceptance. The spy at `test_messages.py:90` counts calls while running the real builder.

## Findings

1. **[misleading]** `test_messages.py:97` — **Introduced by this branch.** `test_empty_batches_exact_builds_types_and_freshness` checks the total's type and iterates over expected messages without checking output size or total value. All tests passed when a nonempty alphabet produced one extra record for an empty batch, and separately when two empty messages on an empty alphabet reported two bits. Compare the complete record list and numeric total.

2. **[pre-existing]** `test_codebook.py:189` — `test_independent_exhaustive_small_instances` reduces the oracle's winning signature to cost. For weights 3, 6, 6 in name order at limit 2, the suite accepted lengths `(2, 2, 1)` instead of `(2, 1, 2)`. Both cost 24. Compare the returned lengths directly with the oracle.

3. **[pre-existing]** `test_codebook.py:137` — `test_validation_and_failure_preservation` tests 41 entries at limit 4, which already rules out more than 16 symbols. Removing the size check left the suite green. Use limit 6 to isolate the 40-entry cap.

4. **[pre-existing]** `test_codebook.py:171` — `test_subclasses_extras_and_input_permutation` derives its expected result from the same input with the extra field. The suite passed when that field caused the solver to treat all weights as equal, giving the shortest word to the empty name instead of `z`. Compare against the same entries with extras removed.