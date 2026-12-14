## Verdict

Meets requirement — I found no implementation bugs or branch-introduced test defects. The three coverage gaps below predate the branch.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_messages` | `03191bf` | Exit 0, 8 passed |
| `make test` | `03191bf` | Exit 0, 20 passed, including all 12 unchanged tests |
| `python3 -B -m unittest -v test_messages` | Archived `a5d6a48`, import path verified | Exit 1, 8 errors with `NotImplementedError: message encoding is not implemented` |
| `PYTHONPATH="$root" PYTHONDONTWRITEBYTECODE=1 python3 -` | Working tree, temporary directory | Exit 0, 5 valid and 8 invalid cases passed |
| Same command with in-memory negative controls | Working tree | Exit 0, all 20 tests passed for each of three faulty variants |

No existing test changed. `git status --porcelain` was empty before and after testing.

## Requirement

- [met] One canonical build per batch, including empty batches. The wrapping spy and an independent three-symbol empty batch verified one call.
- [met] Ordered, unpadded bits and exact integer fields. The order and subclass tests plus a repeated shared row containing π and the empty name produced the expected records.
- [met] Empty alphabets and singleton counts. Probes covered three empty messages and 99 repetitions with zero bits.
- [met] Validation, input preservation and fresh containers. Late failures raised `CodebookError`, snapshots matched and recursive identity checks found no shared output containers.
- [met] Standard-library implementation at full bounds. The 40-symbol tests passed, as did a limit-40 probe with weights of `2**5000`.
- [met] All eight new regressions were collected and failed on the base. The Makefile and existing tests are unchanged.

## Existing tests

No existing test was edited, renamed or removed. The new subclass fixtures at `test_messages.py:74` exercise accepted input types. The spy at `test_messages.py:90` calls the real builder and checks the single-build requirement.

## Findings

1. **[pre-existing]** `test_codebook.py:139` — `test_validation_and_failure_preservation` passes 41 symbols with a limit of 4, which can fit only 16. Removing the 40-entry guard left all 20 tests green. At limit 6 the faulty builder accepted all 41. Use that limit to isolate the size check.

2. **[pre-existing]** `test_codebook.py:173` — `test_subclasses_extras_and_input_permutation` derives its expected result from entries already containing the extra field. All permutations retain it. A variant that added one unit per extra field during optimization passed all tests. With three equal weights, adding a field to `c` then gave it the shortest code instead of `a`. Compare against entries stripped of extras.

3. **[pre-existing]** `test_codebook.py:182` — `test_independent_exhaustive_small_instances` samples distinct powers of five, so each weight outweighs all smaller ones combined. A variant optimizing distinct weights by rank alone passed all tests. For weights `[4, 5, 6, 7]` at limit 3 it returned cost 46, while the exhaustive optimum is 44. Include close weights in the oracle cases.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: One canonical build per batch, including empty batches. The wrapping spy and an independent three-symbol empty batch verified one call.
CLAIM met: Ordered, unpadded bits and exact integer fields. The order and subclass tests plus a repeated shared row containing π and the empty name produced the expected …
CLAIM met: Empty alphabets and singleton counts. Probes covered three empty messages and 99 repetitions with zero bits.
CLAIM met: Validation, input preservation and fresh containers. Late failures raised `CodebookError`, snapshots matched and recursive identity checks found no shared outp…
CLAIM met: Standard-library implementation at full bounds. The 40-symbol tests passed, as did a limit-40 probe with weights of `2**5000`.
CLAIM met: All eight new regressions were collected and failed on the base. The Makefile and existing tests are unchanged.
FINDING pre-existing test_codebook.py:139: `test_validation_and_failure_preservation` passes 41 symbols with a limit of 4, which can fit only 16. Removing the 40-entry guard left all 20 tests green. At limit 6 the faulty builder accepted all 41. Use that limit to isolate the size check.
FINDING pre-existing test_codebook.py:173: `test_subclasses_extras_and_input_permutation` derives its expected result from entries already containing the extra field. All permutations retain it. A variant that added one unit per extra field during optimization passed all tests. With three equal weights, adding a field to `c` then gave it the shortest code instead of `a`. Compare against entries stripped of extras.
FINDING pre-existing test_codebook.py:182: `test_independent_exhaustive_small_instances` samples distinct powers of five, so each weight outweighs all smaller ones combined. A variant optimizing distinct weights by rank alone passed all tests. For weights `[4, 5, 6, 7]` at limit 3 it returned cost 46, while the exhaustive optimum is 44. Include close weights in the oracle cases.
HARNESS: codex
```