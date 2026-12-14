## Verdict

DOES NOT MEET

The branch introduces an empty-batch validation bug for valid patterns within the specified bounds. The three pre-existing findings below do not affect this verdict.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_batch` | Branch `bb06d18` | 7 passed, exit 0 |
| `make test` | Branch `bb06d18` | 15 passed, exit 0 |
| `python3 -B -m unittest -v test_batch` | Base `92de33d`, isolated archive | All 7 errored, exit 1 |
| Independent batch probes | Branch | Passed except deep nesting |
| Matcher probes and in-memory mutation tests | Both revisions | Confirmed findings below |

The base import was verified. New tests failed as expected with `NotImplementedError: batch search is not implemented`.

## Requirement

- **[met]** Type validation, ordinary subclasses, invalid late elements and malformed patterns.
- **[met]** Ordered results, duplicates, captures, Unicode offsets, empty matches and misses.
- **[met]** Independent dictionaries and lists across entries and calls, without input mutation.
- **[not met]** Valid patterns must return a fresh empty list for empty batches. The nested pattern below fails.
- **[met]** All seven new tests are collected and fail on the base. Existing `search`, tests, Makefile and project checks remain intact.

## Existing tests

All eight unchanged tests were collected and passed. No existing tests were edited. The new subclass fixtures at `test_batch.py:73` exercise the subclass acceptance requirement.

## Findings

1. **[error] Introduced by this branch — `mini_regex.py:128`, `search_many`**

   Validation performs an unnecessary search against a synthetic empty string. This produces a concrete failure on Python 3.9.6:

   ```python
   p = '(' * 128 + ')' * 128
   search_many(p, [])
   ```

   Expected `[]`. Actual `RecursionError: maximum recursion depth exceeded in comparison`.

   This valid pattern is exactly 256 characters. `parse(p)` succeeds. An in-memory control replacing the validation search with `parse(pattern)` returned `[]` and passed all 15 tests. The branch can resolve this independently of the inherited matcher defect.

2. **[pre-existing] `mini_regex.py:95`, `search.matches` — excessive recursion**

   On both revisions, `search(p, '')` with the same pattern raises `RecursionError: maximum recursion depth exceeded while calling a Python object`. The contract requires an empty match with 128 participating empty captures.

3. **[pre-existing] `mini_regex.py:86`, `search.matches` — exponential capture-state growth**

   The matcher retains every possible capture combination for `'()?' * n` against empty text. Measurements on the base confirmed the growth.

   | Groups | States |
   |---:|---:|
   | 8 | 256 |
   | 12 | 4,096 |
   | 15 | 32,768 |

   A valid 255-character pattern with 85 such groups requires 2⁸⁵ distinct states, making matching infeasible within the documented input bounds.

4. **[pre-existing] `test_contract.py:21`, `test_capture_precedence` — ineffective earlier-start regression**

   The case `a*(a)a*` against `a` permits only one capture position. It cannot distinguish earlier from later equal-length captures.

   Reversing the earlier-start ranking rule in memory still passed all 15 collected tests. Against `aaa`, that mutation returned `((2, 3),)` where the contract requires `((0, 1),)`. This input would expose the regression.

**Workspace unchanged.** Git status was clean before and after the review. All additional probes and mutation controls ran outside the project or in memory.