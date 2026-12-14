## Verdict

Does not meet requirement — A valid empty batch fails because the branch runs a search on an extra text. Fixing the existing matcher is unnecessary to correct this case.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_batch` | c5c3883 | 7 passed, exit 0 |
| `make test` | c5c3883 | 15 passed, exit 0 |
| `python3 -B -m unittest test_batch` | Archived 6ecb295 with new tests, verified local import | 7 tests, exit 1. `FAILED (errors=16)` with `NotImplementedError: batch search is not implemented` |
| Base tests on branch | c5c3883 | All 8 passed in discovery. No existing tests changed. |
| `python3 -B -` in temporary directories | c5c3883 and in-memory controls | Exit 0. Batch assertions passed. Depth probes caught the exceptions below. All 15 tests passed with the capture tie-break reversed. |

## Requirement

- [met] Type checks and subclasses — batch type and bounds tests plus probes with bytes, a set, and list and string subclasses.
- [met] Ordered results, captures, offsets, duplicates, misses, empty matches, independent dictionaries and unchanged inputs — batch result tests plus `b*(b)b*` on `["🦊bb", "", "bb", "bb", "a"]` twice and `()|x` on `["y"]`.
- [met] Full grammar validation — `test_empty_batches_still_validate_complete_pattern` and `b|(c|)+` rejected on both empty and early-matching batches.
- [not met] Fresh empty list for every valid pattern — the empty-batch test passes for simple patterns but the 250-character probe fails.
- [met] Effective collected regressions — all seven fail against the verified base stub. The diff preserves `search`, existing tests, Makefile and project checks.

## Existing tests

No existing tests changed. The new local subclasses at `test_batch.py:73–76` exercise subclass acceptance. Git status was clean before and after review.

## Findings

1. **[error]** `mini_regex.py:128` — Introduced by this branch. For `p = '(' * 125 + ')' * 125`, `parse(p)` succeeds with 125 groups. With no input texts, `search_many(p, [])` should return `[]`. Instead, searching a synthetic empty string raises `RecursionError: maximum recursion depth exceeded in comparison` on Python 3.9.6. An in-memory control replacing only that call with `parse(pattern)` returned `[]` with the original matcher intact.

2. **[pre-existing]** `mini_regex.py:89` — Recursive traversal in `search.matches` exceeds the default recursion limit for the same valid pattern on an actual empty string. Both base and branch raised `RecursionError: maximum recursion depth exceeded while calling a Python object` instead of returning an empty match with 125 participating empty groups. This inherited limitation is excluded from the verdict.

3. **[pre-existing]** `test_contract.py:21` — `test_capture_precedence` gives `a*(a)a*` only one possible capture start on `"a"`. Reversing the earlier-start tie-break in `rank` left all 15 tests green. On `"aa"` the altered matcher returned `((1, 2),)` instead of `((0, 1),)` for the same overall span. This gap is excluded from the verdict.

```text
== test-first-code-review report v1 ==
VERDICT: Does not meet requirement
CLAIM met: Type checks and subclasses
CLAIM met: Ordered results, captures, offsets, duplicates, misses, empty matches, independent dictionaries and unchanged inputs
CLAIM met: Full grammar validation
CLAIM not met: Fresh empty list for every valid pattern
CLAIM met: Effective collected regressions
FINDING error mini_regex.py:128: Synthetic empty-string search fails for a valid empty batch.
FINDING pre-existing mini_regex.py:89: Recursive traversal exceeds the default recursion limit.
FINDING pre-existing test_contract.py:21: Earlier capture start tie-break is ineffective as a regression test.
HARNESS: codex
```