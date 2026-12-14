## Verdict

Meets requirement — I found no implementation defect in either function. Both findings concern unchanged tests and do not affect the new API verdict.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_messages` | 51ce9c5 | Exit 0, 8 passed |
| `make test` | 51ce9c5 | Exit 0, 20 passed |
| Same targeted command in an archive with the new tests | c7537a2 | Exit 1, 8 errors from the archived stub at `codebook.py:80` |
| `python3 -B -` API probes in a temporary directory | 51ce9c5 | Exit 0, 5 valid and 9 invalid cases passed |
| `python3 -B -` in-memory negative controls | 51ce9c5 | Exit 0, all 20 tests passed with each defect described below |

Base failure excerpt

```text
NotImplementedError: message encoding is not implemented
FAILED (errors=8)
```

## Requirement

- **[met]** One build per batch, including empty batches. The wrapping spy at `test_messages.py:90` and a three-symbol empty-batch probe confirmed this.
- **[met]** Exact records, canonical bits, ordering, repetitions, empty names, subclasses and integer fields. The order and type tests plus a shared subclass message containing `β`, `""`, `Z`, `β` verified `1101011`.
- **[met]** Empty and singleton alphabets and full bounds. Probes extended the collected cases to three empty messages, 17 singleton repetitions and 40 symbols with limit 40 and a weight of 2⁴⁰⁹⁶.
- **[met]** Validation, input preservation and fresh containers. The late-failure and freshness tests plus probes checked malformed batches, invalid books, late errors, input snapshots and container identities across calls.
- **[met]** All eight new regressions fail on the base. The implementation uses only the standard library.

## Existing tests

No existing test or Makefile changed. The full suite ran all 12 original tests. The new spy wraps the real builder to check the single-build requirement. `git status --porcelain` was empty before and after testing.

## Findings

1. **[pre-existing] `test_codebook.py:139` — The collection-size regression cannot detect a missing size guard.**

   `test_validation_and_failure_preservation` passes 41 entries with limit 4 at line 145. Only 16 symbols fit, so the capacity check masks a missing size guard.

   Removing the guard at `codebook.py:10` left all 20 tests green and allowed 41 entries at limit 6. Use limit 6 for this case to isolate the 40-entry cap.

2. **[pre-existing] `test_codebook.py:182` — The exhaustive regression misses incorrect weighted optimization.**

   `test_independent_exhaustive_small_instances` samples distinct powers of five, so it misses tradeoffs between similarly weighted symbols. Optimizing with `w + w**2 // 10` while reporting the original weighted cost passed all 20 tests.

   For weights `[40, 50, 60, 70]` and limit 3, that version chose lengths `[3, 3, 2, 1]` costing 460. The optimum is `[2, 2, 2, 2]` costing 440. Adding this case would catch the regression.