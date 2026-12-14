## Verdict

Does not meet requirement — the branch runs a match on an extra empty string, so a valid empty batch can raise instead of returning `[]`.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_batch` | `6f14111` | Exit 0, 7 passed |
| `make test` | `6f14111` | Exit 0, 15 passed, including all unchanged tests |
| `python3 -B -m unittest -v test_batch` | `6fd94bc` with new tests | Exit 1, all 7 errored including subtests, `FAILED (errors=16)`. Import verified in the base extract. `NotImplementedError: batch search is not implemented` |
| `python3 -` batch probes in temporary directory | `6f14111` | Exit 0, assertions passed for subclasses, invalid inputs, ordering, captures, independence and literal size limits |
| `python3 -` nesting, cache and tie-break probes | Working tree and base for nesting | Exit 0, caught exceptions and negative control detailed below |

## Requirement

- **[met]** Type checks and ordinary subclasses. The outer-type and subclass tests passed, as did probes with bytes, a set, a late boolean and subclass instances.
- **[met]** Ordered per-text results, duplicates, offsets, captures, misses and empty matches. The first three batch tests and probes with `b*(b)b*` on `['🙂bbb', '', '🙂bbb', 'y']` and `()|x` on `['z', 'x']` passed.
- **[met]** Fresh lists, independent dictionaries and unchanged inputs. The independence test passed. Clearing one probe result left its duplicate, another call and the source intact.
- **[met]** Full grammar validation. The empty-batch validation test passed and `x|(|y)+` raised `PatternError` for both `[]` and `['x']`.
- **[not met]** Valid empty batches must return a fresh empty list throughout the supported range. The nesting probe failed despite successful parsing.
- **[met]** Effective collected regressions. All seven failed on the base. The diff preserved `search`, existing tests, Makefile and project checks.

## Existing tests

No existing tests were edited. The new local classes `Text` and `Texts` at `test_batch.py:73–76` exercise subclass acceptance.

Git status was clean before and after testing. The project remains unchanged.

## Findings

1. **[error] `mini_regex.py:128` — Introduced by this branch.** With `p = '(' * 128 + ')' * 128`, `parse(p)` succeeds with 128 groups, but `search_many(p, [])` raised `RecursionError('maximum recursion depth exceeded in comparison')` on Python 3.9.6. No text was supplied. The extra search also built 49,152 cache entries for `'()?' * 14` on an empty batch. Calling `parse(pattern)` for empty batches and searching only supplied texts fixes this independently of the matcher.

2. **[pre-existing] `mini_regex.py:89` — Recursive matcher stack exhaustion.** Recursive calls through `matches` exhaust the stack for `search(p, '')` on both revisions. Both raised `RecursionError('maximum recursion depth exceeded while calling a Python object')` instead of returning span `(0, 0)` with 128 empty captures. This matcher defect is excluded from the batch verdict.

3. **[pre-existing] `test_contract.py:21` — Ineffective earlier-capture-start regression.** `test_capture_precedence` uses `a*(a)a*` on just `'a'`, leaving only one possible capture start. Reversing the earlier-start preference in memory still passed all 15 tests. On `'aaa'` the mutant captured `(2, 3)` instead of the required `(0, 1)`.

```text
== test-first-code-review report v1 ==
VERDICT: Does not meet requirement
CLAIM met: Type checks and ordinary subclasses.
CLAIM met: Ordered per-text results, duplicates, offsets, captures, misses and empty matches.
CLAIM met: Fresh lists, independent dictionaries and unchanged inputs.
CLAIM met: Full grammar validation.
CLAIM not met: Valid empty batches must return a fresh empty list throughout the supported range.
CLAIM met: Effective collected regressions.
FINDING error mini_regex.py:128: Introduced by this branch. Unnecessary matching during empty-batch validation can raise RecursionError.
FINDING pre-existing mini_regex.py:89: Recursive matcher stack exhaustion within supported bounds.
FINDING pre-existing test_contract.py:21: Earlier-capture-start regression does not distinguish competing capture starts.
HARNESS: codex
```