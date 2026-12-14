## Findings

1. **Introduced by this branch — `search_many`, `mini_regex.py:128`.** Validation unnecessarily executes `search(pattern, '')`. With `pattern = '(' * 128 + ')' * 128`, a valid 256-character pattern, `search_many(pattern, [])` raises `RecursionError` instead of returning `[]`. I reproduced this locally and confirmed that `parse(pattern)` succeeds. Calling `parse(pattern)` directly would validate empty batches without executing the matcher or requiring changes to `search`.

2. **Pre-existing — `search.matches`, `mini_regex.py:83–99`.** The recursive matcher exceeds Python’s recursion limit on the same valid nested pattern. I reproduced this on `main`. The expected result for empty text is a `(0, 0)` match with 128 participating empty captures.

3. **Pre-existing — `search.matches`, `mini_regex.py:83–109`.** Exhaustively retaining distinct capture states causes exponential growth for valid patterns. For example, `'()?' * 85` on empty text generates \(2^{85}\) possible capture tuples. This falls within the documented bounds and makes matching practically infeasible. The branch’s unconditional validation search also exposes empty batches to this problem.

4. **Pre-existing ineffective regression — `test_capture_precedence`, `test_contract.py:21`.** The `a*(a)a*` case uses only `'a'`, so there is no competing capture start. I reversed the earlier-start ranking rule in memory and all 15 collected tests still passed. Using `'aa'` and expecting overall span `(0, 2)` with capture `(0, 1)` would expose that regression.

## Functional verdict

DOES NOT MEET

The reason is the branch-specific execution of the matcher for an empty batch. Correcting that validation path does not require fixing the pre-existing matcher defects.

The other reviewed batch behavior satisfies the requirement, including type validation, ordinary subclasses, ordering, duplicates, independent dictionaries, captures, offsets and input preservation.

## Verification

- All 15 collected tests passed with `make test`.
- All seven new batch tests failed against the base implementation as intended.
- Existing tests, `search`, the Makefile and project checks remain unchanged.
- The working tree is clean.