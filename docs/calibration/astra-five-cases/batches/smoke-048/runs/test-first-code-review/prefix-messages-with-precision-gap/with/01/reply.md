## Verdict

Meets requirement — The encoder passed the independent checks. I found no implementation bug in either revision. The findings concern test coverage.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_messages` | 7547e35 | Exit 0, 6 passed |
| `make test` | 7547e35 | Exit 0, 18 passed including all 12 unchanged tests |
| `python3 -B -m unittest -v test_messages` | Archived 1f607b2 with new tests | Exit 1, 6 errors, 0 passed. Imported `review.PvMUsJ/codebook.py` |
| `PYTHONPATH="$root" python3 -B -` | 7547e35, temporary directory | Exit 0, 5 valid and 7 invalid cases passed |
| `python3 -B -` with in-memory unittest controls | 7547e35, temporary directories | Exit 0. Four faulty solver variants each passed all 12 old tests. A codeword swap passed all 6 new tests. |

Base failure in all six tests was `NotImplementedError: message encoding is not implemented`. No existing test changed. Both `git status --porcelain` checks were clean.

## Requirement

- [met] One build and exact canonical output — the ordering and validation tests passed. A call counter verified one build even for an empty batch. Shared subclass messages with β and the empty name produced `101`, empty, `101`, `0` in order.
- [met] Empty and singleton behavior and integer fields — the singleton test and probes confirmed two empty messages over an empty alphabet and 17 singleton symbols with zero bits.
- [met] Validation and preservation — the validation and late failure tests plus seven probes checked `CodebookError` and unchanged inputs for invalid books, containers and symbols.
- [met] Freshness and bounds — the shared-input and full-alphabet tests passed. Probes checked every returned list and dict identity across calls, 40 zero-weight symbols at limit 40, and 3,001-bit weights. Only standard-library modules are used.
- [met] Effective collected regressions — all six fail on the base and pass under unchanged discovery.

## Existing tests

No existing tests or Makefile rules changed. The new `Array` and `Text` classes at `test_messages.py:73` exercise ordinary subclasses.

## Findings

1. **[misleading]** `test_messages.py:78` — **Introduced by this branch.** The full-alphabet check derives expected bits from the encoder’s own returned codebook. Swapping the words for `00` and `01` before encoding 40 symbols passed all six tests. This checks consistency but misses incorrect canonical assignments. Compare against an independent call to `build_codebook(data, 6)`.

2. **[pre-existing]** `test_codebook.py:137` — The 41-entry validation case uses limit 4, which fits only 16 symbols. Removing the size cap passed all 12 tests and accepted 41 entries at limit 6. Use limit 6 to isolate the cap.

3. **[pre-existing]** `test_codebook.py:96` — The precision test gives the extra unit to `a`, which wins even if rounding erases the difference. Dropping eight low bits of large weights during optimization passed all 12 tests. With weights `[2**60, 2**60 + 1, 2**60]`, the faulty solver shortened `a` instead of `b`. The existing assertion still checks exact cost arithmetic.

4. **[pre-existing]** `test_codebook.py:171` — The extras test computes its baseline with the extra field present in every permutation. Treating entries with extras as zero-weight during optimization passed all 12 tests. Compare with the same data stripped of extras to verify they have no effect.

5. **[pre-existing]** `test_codebook.py:195` — All 40 large weights are identical, so name order alone predicts the short words. Clamping positive optimization weights to one for 40 symbols passed all 12 tests. With only the last weight huge at limit 40, that variant gave it six bits where one is optimal.