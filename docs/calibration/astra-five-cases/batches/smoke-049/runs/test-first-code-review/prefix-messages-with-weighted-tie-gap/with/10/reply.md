## Verdict
Meets requirement

MEETS

I found no implementation defect in either function. All eight new regression tests fail on the base. I identified one branch test coverage gap and three pre-existing gaps, detailed below.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_messages` | cf9d422 | Exit 0, 8 passed |
| `make test` | cf9d422 | Exit 0, 20 passed |
| `python3 -B -m unittest -v test_messages` | Base 46572b1 with new tests | Exit 1, 8 errors |
| `python3 -B -` independent probes | cf9d422 | Exit 0, 5 valid cases twice and 7 invalid cases passed |
| `python3 -B -` in-memory negative controls | cf9d422 | Exit 0, confirmed the assertion gaps below |

The base run imported its own extracted `codebook.py`. Its failure output included:

```text
NotImplementedError: message encoding is not implemented
FAILED (errors=8)
```

The first freshness probe tracked an expired temporary list and raised `AssertionError`. The corrected probe retained both results and compared their identities with the actual inputs successfully.

Git status was clean before and after testing. The project remains unchanged.

## Requirement

- **[met]** One canonical build, including empty batches, full bounds and standard-library implementation. Verified with the builder spy, binding-limit tests and independent 40-symbol, limit-40 probe.
- **[met]** Exact ordered message records, integer counts and totals, repetitions, subclasses and empty names. Verified with collected tests and a shared subclass message encoding to `110010`.
- **[met]** Empty and singleton alphabets. Independent probes included three empty messages and 91 singleton occurrences.
- **[met]** Validation, input preservation and fresh containers. Seven independent rejection probes and repeated-call identity checks passed.
- **[met]** Effective collected regressions fail on the base. The original tests and Makefile are intact.

## Existing tests

No existing test changed. The full suite therefore ran the original tests directly against the branch.

The new spy at `test_messages.py:90` wraps the real builder to verify the one-build requirement.

## Findings

1. **[misleading] Introduced by this branch — `test_messages.py:86-103`, `test_empty_batches_exact_builds_types_and_freshness`.** For a nonempty alphabet and empty batch, the assertion loop checks no records and the total is checked only for type. All 20 tests passed when I modified the encoder in memory to insert a spurious empty record in this case. Assert the complete messages list and exact total for every fixture.

2. **[pre-existing] `test_codebook.py:189-190`, `test_independent_exhaustive_small_instances`.** The exhaustive test discards the oracle’s length signature after computing cost. Reversing tie preference changed 31 results while this test passed. For weights `[3, 6, 6]` at limit 2, it accepted `[2, 2, 1]` instead of `[2, 1, 2]`. Compare the complete signature as well as cost.

3. **[pre-existing] `test_codebook.py:137-143`, `test_validation_and_failure_preservation`.** The 41-entry rejection uses limit 4, which accommodates only 16 symbols. Removing the collection-size check left all 20 tests green and allowed 41 symbols at limit 6. Use limit 6 to isolate the size restriction.

4. **[pre-existing] `test_codebook.py:168-173`, `test_subclasses_extras_and_input_permutation`.** The permutation test derives its expected result from the same input containing extra fields. All 20 tests passed when an in-memory modification made optimization ignore weights whenever an extra field was present, raising this fixture’s cost from 15 to 18. Compare against equivalent entries without extras.

These are demonstrated regression-test weaknesses. The current implementation produced the correct results in each case, and the inherited gaps do not affect the new API’s functional verdict.