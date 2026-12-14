## Verdict

Meets requirement — I found no implementation defect in either API. Both findings predate the branch and do not affect the functional verdict for `encode_messages`.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_messages` | 83b3857 | 8 passed, exit 0 |
| `make test` | 83b3857 | 20 passed, exit 0 |
| `python3 -B -m unittest -v test_messages` | a31b78e with new tests, verified import from extracted base | 8 errors, exit 1 |
| `python3 -B -` with independent API checks | 83b3857 | 5 valid and 8 invalid cases passed, exit 0 |
| `python3 -B -` with in-memory changes to the solver | 83b3857 | All 20 passed with each defect described below, exit 0 |

All eight base errors reached the stub and raised `NotImplementedError: message encoding is not implemented`. The full suite included all 12 unchanged base tests. `git status --porcelain` was empty before and after testing.

## Requirement

- [met] Build once even for empty batches and reject invalid inputs. The build spy and validation tests passed, as did probes with an empty batch, duplicate entries, malformed containers and late invalid symbols.
- [met] Preserve order, repetitions, empty names and messages, canonical bits and exact integer counts. The encoding and singleton tests passed. A shared list subclass containing `['β', '', 'B', 'β']` encoded as `1101011` both times. Seventeen singleton symbols produced zero bits.
- [met] Preserve inputs and return fresh containers. The freshness and late failure tests passed. Probes checked input snapshots and container identities across calls, including three empty messages with an empty alphabet.
- [met] Support the full bounds using the standard library. The binding-limit and full-alphabet tests passed. At limit 40 with 40 equal weights of `2**4096`, the output matched 24 five-bit words followed by 16 six-bit words.
- [met] Add effective collected regressions and preserve existing tests and the Makefile. All eight new tests failed on the base and passed on the branch. The diff confirmed file preservation.

## Existing tests

No existing test or Makefile change. The new spy at `test_messages.py:90` wraps the real builder to verify one call.

## Findings

1. **[pre-existing]** `test_codebook.py:139` — `test_validation_and_failure_preservation` passes 41 entries with a four-bit limit at line 145. Only 16 symbols fit, so capacity alone triggers the expected error. Removing the size check left all 20 tests green while the modified solver accepted 41 entries at limit 6. A six-bit limit would isolate the 40-entry cap.

2. **[pre-existing]** `test_codebook.py:173` — `test_subclasses_extras_and_input_permutation` derives its expected result from the same entries with the extra field present. Permutations preserve that field. All 20 tests passed when I made the solver treat the marked symbol as weight zero during optimization and report cost using the original weights. Adding the field then changed cost from 15 to 17. Comparing with plain entries stripped of extras would catch this.