## Verdict

Meets requirement — All eight new tests passed on the branch and errored on the base. The one regression gap predates the branch.

MEETS

## Findings

1. **[pre-existing]** `test_codebook.py:139` — `test_validation_and_failure_preservation` tries 41 entries with a four-bit limit at line 145. Only 16 symbols fit, so infeasibility alone raises `CodebookError`. Removing the 40-entry guard in a temporary copy left all 20 tests green while the solver accepted 41 entries at limit 6. Use limit 6 for this case to isolate the size rule. The production guard is correct.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_messages` | 60943c8 | Exit 0, 8 passed |
| `make test` | 60943c8 | Exit 0, 20 passed, including all 12 unchanged tests |
| `python3 -B -m unittest -v test_messages` | 92f6407 with new tests, verified import from temporary archive | Exit 1, `NotImplementedError: message encoding is not implemented`, `FAILED (errors=8)` |
| `python3 -B -` with temporary API probes | 60943c8 | Exit 0, 4 valid and 6 invalid cases passed |
| `python3 -B -m unittest test_codebook test_messages` | Temporary copy without size guard | Exit 0, 20 passed |

## Requirement

- [met] One build per batch and exact output — lines 86–107 of `test_messages.py` and probes with empty and shared batches verified call counts, values and integer types.
- [met] Canonical order, repetitions, subclasses and bounds — lines 8–18 and 73–84 plus a 40-symbol probe at limit 40 with 2,049-bit weights and repeated subclass strings.
- [met] Empty alphabet, names and singleton counts — lines 20–32 and 86–107 plus three empty messages and 17 empty-name symbols encoded in zero bits.
- [met] Validation and input preservation — lines 34–52 plus probes for oversized entries, malformed containers, late invalid symbols and an empty alphabet.
- [met] Fresh containers and distinct records — lines 54–71 plus identity checks across calls, shared rows and inputs.
- [met] Collected regressions and standard-library use — all eight tests distinguish the base. The diff adds no dependencies.

## Existing tests

No existing tests or Makefile changes. The new spy at `test_messages.py:90` wraps the real builder to check the single-build requirement. Git status was clean before and after review.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: One build per batch and exact output — lines 86–107 of `test_messages.py` and probes with empty and shared batches verified call counts, values and integer typ…
CLAIM met: Canonical order, repetitions, subclasses and bounds — lines 8–18 and 73–84 plus a 40-symbol probe at limit 40 with 2,049-bit weights and repeated subclass stri…
CLAIM met: Empty alphabet, names and singleton counts — lines 20–32 and 86–107 plus three empty messages and 17 empty-name symbols encoded in zero bits.
CLAIM met: Validation and input preservation — lines 34–52 plus probes for oversized entries, malformed containers, late invalid symbols and an empty alphabet.
CLAIM met: Fresh containers and distinct records — lines 54–71 plus identity checks across calls, shared rows and inputs.
CLAIM met: Collected regressions and standard-library use — all eight tests distinguish the base. The diff adds no dependencies.
FINDING pre-existing test_codebook.py:139: `test_validation_and_failure_preservation` tries 41 entries with a four-bit limit at line 145. Only 16 symbols fit, so infeasibility alone raises `CodebookError`. Removing the 40-entry guard in a temporary copy left all 20 tests green while the solver accepted 41 entries at limit 6. Use limit 6 for this case to isolate the size rule. The production guard is correct.
HARNESS: codex
```