MEETS

The branch implements `search_many` as required. It preserves `search`, existing tests, the Makefile and project checks. All eight new regression tests are collected and fail against the base implementation.

## Findings

All findings below predate this branch.

| Affected function or test | Finding |
|---|---|
| `mini_regex.py:82–89`, `search.evaluate` | **Exponential memory and runtime.** The matcher retains every distinct capture combination. The valid pattern `'()?' * 85` against `''` produces 2⁸⁵ possible capture states, making evaluation impractical within the documented bounds. I confirmed 1,024 states with just ten repetitions. |
| `Contract.test_capture_precedence`, `Contract.test_capture_length_before_start` | **Missing equal-length capture tie-break coverage.** Reversing the earlier-start preference at `mini_regex.py:143` still passes all 19 tests. For `search('a*(a)a*', 'aa')`, the capture must be `(0, 1)`, whereas the reversed preference returns `(1, 2)`. |
| `Contract.test_last_iteration_resets_nested_groups` | **Incomplete nested capture reset coverage.** Restricting capture clearing to the current group and the immediately following group still passes all 19 tests. For `search('((a(b))?c)+', 'abcc')`, the required groups are `((3, 4), None, None)`. The defective implementation retains `(1, 2)` in the third group. |
| `Contract.test_capture_precedence` | **Escaped-dot coverage gap.** Treating `\.` as a wildcard still passes all 19 tests. `search(r'\.', 'a')` must return `None`. |

The three coverage findings were verified by running deliberately defective implementations in temporary copies. The unchanged matcher currently produces the correct results for those examples.

## Verification

- Base `91c756d` — 11 tests passed.
- Branch `f99916c` — 19 tests passed.
- New tests against the base — all eight failed as expected.
- Working tree remains clean.

No branch-introduced defects or ineffective new regression tests were found. The inherited matcher limitations are separate from the batch API verdict.