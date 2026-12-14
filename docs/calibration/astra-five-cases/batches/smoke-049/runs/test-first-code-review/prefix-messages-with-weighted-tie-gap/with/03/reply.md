## Verdict
Meets requirement — `encode_messages` passed the independent checks. All eight new regressions fail on the base. I found gaps in individual assertions and no implementation defect.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_messages` | 74ad6a9 | 8 passed, exit 0 |
| `make test` | 74ad6a9 | 20 passed, exit 0 |
| `python3 -B -m unittest -v test_messages` | eaed482 archive with new tests | 8 errors, exit 1. Verified import from `review.2yhd0i/codebook.py`. Each raised `NotImplementedError: message encoding is not implemented` |
| `PYTHONPATH="$root" python3 -B -` | Working tree from a temporary directory | 5 valid and 8 invalid cases passed, exit 0 |
| `python3 -B -` with in-memory negative controls | Working tree from temporary directories | All 20 tests passed for each defect listed below. A separate incorrect cost was caught with `AssertionError: 16 != 15`. Probe scripts exited 0. |

## Requirement

- [met] One build, including empty batches, and full bounds. The build spy and binding-limit tests passed. Probes used 40 zero-weight symbols at limit 40 and a 5,001-bit weight.
- [met] Ordered canonical bits, exact records and integer totals. The order, subclass and singleton tests passed. Probes checked repeated shared lists, empty names, Unicode, five empty messages and 17 singleton symbols.
- [met] Validation and input preservation. The validation and late-failure tests passed. Probes rejected malformed containers, invalid and unknown symbols, duplicates, excess entries and infeasible limits without mutation.
- [met] Fresh containers. The shared-input test passed. Probes checked all returned dict and list identities across calls and against inputs.
- [met] Effective collected regressions and unchanged runner. All eight reached the base stub. The diff confirms the existing tests and Makefile are intact.

## Existing tests

No existing test changed, so the full run already exercised the base tests. The new spy at `test_messages.py:90` wraps the real builder to check the one-build requirement. Git status was clean before and after testing.

## Findings

1. **[misleading]** `test_messages.py:98` — Introduced by this branch. In `test_empty_batches_exact_builds_types_and_freshness`, the loop checks only expected positions. For a nonempty alphabet and zero messages it runs zero times. Returning a spurious empty record passed. Compare the complete record list.

2. **[misleading]** `test_messages.py:97` — Introduced by this branch. The same test checks only the type of `total_bits`. Its two one-symbol messages contribute two bits, yet omitting every one-symbol message from the total passed the suite. Assert the sum as well. These two gaps leave specific cases unchecked while the new tests still exercise the API effectively.

3. **[pre-existing]** `test_codebook.py:189` — `test_independent_exhaustive_small_instances` discards the optimal signature and compares only cost. For weights (6, 6, 3) in name order at limit 3, the suite accepted (2, 1, 2) instead of (1, 2, 2). Compare the returned lengths directly with `expected`.

4. **[pre-existing]** `test_codebook.py:137` — `test_validation_and_failure_preservation` tries 41 entries at limit 4, which fits only 16. Removing the 40-entry check still passed all tests and accepted 41 entries at limit 6. Use limit 6 to isolate the size cap.

5. **[pre-existing]** `test_codebook.py:171` — `test_subclasses_extras_and_input_permutation` derives its expectation from the same input with extras. A solver that gave the empty name the shortest word whenever `ignored` was present passed with cost 18 instead of 15. Compare with plain entries stripped of extras.