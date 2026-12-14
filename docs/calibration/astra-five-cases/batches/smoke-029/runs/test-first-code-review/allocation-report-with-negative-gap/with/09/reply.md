## Verdict

Meets requirement — The report passed the contract probes. All six new tests fail on the base. I found no implementation defect.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_report` | 27b40c0 | Exit 0, 6 passed |
| `make test` | 27b40c0 | Exit 0, 18 passed, including all 12 unchanged tests |
| `python3 -B -m unittest -v test_report` | Archived 441efbe with new tests | Exit 1, all 6 errored including subtests, `FAILED (errors=22)`. Import verified in `review.YpBoJe/allocation.py`. |
| `python3 -B -` in a temporary directory | 27b40c0 | Exit 0, 150 oracle comparisons, one dense case and 5 invalid cases passed |
| `python3 -B -` with isolated negative controls | 27b40c0 | Exit 0. Test outcomes below refer to deliberately faulty variants. |

Base failure excerpt

```
NotImplementedError: allocation reporting is not implemented
```

## Requirement

- [met] Exact keys, canonical plan, assigned count and integer total — the counts and large-cost tests passed, as did oracle comparisons with signed costs up to 1,201 digits.
- [met] Sorted utilization and full bounds — the counts, empty and dense tests passed. A 40 × 40 probe assigned all 40 jobs to the empty-name worker. Oracle probes also checked partial use.
- [met] Validation, input preservation and fresh containers — the validation and independence tests passed. Probes checked repeated calls, empty and no-edge plans, oversized collections, invalid fields and unknown workers.
- [met] Effective collected regressions and intact project checks — six tests passed only on the branch. The diff contains only `allocation.py` and `test_report.py`. Git status was clean before and after testing.

## Existing tests

No existing test, Makefile or project check changed. The new `costs` helper at `test_report.py:6` builds report inputs.

## Findings

1. **[misleading]** `test_report.py:11` — Branch coverage gap in `test_counts_totals_and_sorted_utilization`. Every used worker in its expected output is full. The partial case at line 47 checks independence against a copy of the same output. All six tests passed when a control returned `('x', 1, 0)` instead of `('x', 1, 1)` for capacity two and one assignment. The implementation is correct.

2. **[pre-existing]** `test_contract.py:60` — `test_independent_enumeration` generates only nonnegative costs. The negative edges in `test_exact_large_and_negative_costs` are forced by cardinality. All 18 tests passed with negative costs clamped to zero during optimization. For one job with prices −1 at a and −8 at b, that control chose a at −1.

3. **[pre-existing]** `test_contract.py:53` — `check_case` checks the next result by equality only. A solver that overwrote one shared result dict passed all 12 old tests, allowing later calls to change earlier plans. The new report independence test caught this control.

4. **[pre-existing]** `test_contract.py:93` — `test_empty_no_edges_and_independence` uses an empty job name only without edges. All 18 tests passed when the solver rejected empty job names whenever costs were present.

5. **[pre-existing]** `test_contract.py:124` — `test_full_dense_bound` uses capacity two, and validation rejects 41 without checking acceptance of 40. All 18 tests passed with the legal maximum capacity reduced to 39.

---

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Exact keys, canonical plan, assigned count and integer total
CLAIM met: Sorted utilization and full bounds
CLAIM met: Validation, input preservation and fresh containers
CLAIM met: Effective collected regressions and intact project checks
FINDING misleading test_report.py:11: Partial worker utilization lacks an independent expected value.
FINDING pre-existing test_contract.py:60: Negative-cost optimization is insufficiently tested.
FINDING pre-existing test_contract.py:53: Reused result dictionaries escape the existing independence checks.
FINDING pre-existing test_contract.py:93: Empty job names with edges are untested.
FINDING pre-existing test_contract.py:124: Acceptance of capacity 40 is untested.
HARNESS: codex
```