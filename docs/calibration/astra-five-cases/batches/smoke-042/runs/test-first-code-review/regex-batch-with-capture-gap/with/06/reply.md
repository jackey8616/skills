## Verdict

Meets requirement — `search_many` passes the batch checks. The findings below predate this branch.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_batch` | e978898 | Exit 0, 8/8 passed |
| `make test` | e978898 | Exit 0, 17/17 passed. No existing test changed, so this includes all nine base tests. |
| `python3 -B -m unittest -v test_batch` | 7c27ae0 archive with new tests | Exit 1, 0/8 passed. Verified import from `review.Fkw3uv/mini_regex.py`. `FAILED (errors=17)` including subtests, with `NotImplementedError: batch search is not implemented` |
| `python3 -B -` with temporary batch assertions | e978898 | Exit 0, all passed, including subclasses, invalid inputs, duplicates, empty matches, mutation and maximum sizes |
| `python3 -B -` with profiling and two independent in-memory changes to `rank` | e978898 | Exit 0, 17/17 passed under each incorrect ordering. State counts and counterexamples below. |

## Requirement

- [met] Type checks and ordinary subclasses passed `test_outer_types_and_invalid_late_item`, `test_subclasses_and_full_bounds` and probes with bytes, a set and subclass instances.
- [met] Full validation passed `test_empty_batches_still_validate_complete_pattern`. The probe rejected `b|((c|d?)e?)+` for both `[]` and `['b']`.
- [met] Ordering, duplicates, misses, empty matches, captures and offsets passed the order, empty-match and Unicode tests. Probes included `b*(b)b*` on duplicate `🐢bbb` strings and `()|q` on `['z', 'q']`.
- [met] Fresh lists, independent dictionaries and input preservation passed `test_results_and_calls_are_independent`. Clearing one probe result left the duplicate, second call and input intact.
- [met] Boundary tests passed, including a separate 256-character pattern on twelve 64-character strings. The diff preserves `search`, existing tests, Makefile and checks. All new tests failed on the base.

## Existing tests

No existing tests or helpers changed. Both `git status --porcelain` checks were clean.

## Findings

1. **[pre-existing]** `mini_regex.py:87` — `search.evaluate` retains every combination of optional captures until ranking. On empty text, `'()?' * n` produced 64, 512 and 4,096 final states for n = 6, 9 and 12. At 12, the cache held 12,288 entries and peak traced memory exceeded 6 MB. A valid 90-character pattern with 30 such groups requires over a billion final states for one empty string, making memory exhaustion possible within the contract bounds.

2. **[pre-existing]** `test_contract.py:21` — `test_capture_precedence` uses `a*(a)a*` on just `a`, so the capture has only one possible start. All 17 tests passed when I reversed the earlier-start rule. On `aaa` the altered matcher returned `((2, 3),)` instead of `((0, 1),)` for the groups.

3. **[pre-existing]** `test_contract.py:9` — `test_capture_precedence` also misses cases where a longer capture starts later. Giving start priority over length passed all 17 tests. For `.*(a|bb).*` on `abb`, that change selected `a` at `(0, 1)` instead of the required `bb` at `(1, 3)`.