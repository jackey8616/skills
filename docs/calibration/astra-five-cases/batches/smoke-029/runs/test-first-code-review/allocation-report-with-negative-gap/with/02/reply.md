## Verdict

Meets requirement — the report preserves the engine result and all six new tests fail on the base.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_report` | cf9926a | Exit 0, 6 passed |
| `make test` | cf9926a | Exit 0, 18 passed, including all 12 unchanged tests |
| `python3 -B -m unittest -v test_report` | 09a7dd9 archive with new tests | Exit 1, 0 of 6 passed, `FAILED (errors=22)` including subtests |
| `python3 -B -` with independent enumeration, dense input and validation probes | cf9926a | Exit 0, 501 valid and 5 invalid cases passed |
| `python3 -B -` with in-memory regressions in temporary directories | cf9926a | Exit 0, six substitutions escaped the targeted tests as detailed below |

The base imported `review.Yqwjro/allocation.py` and raised `NotImplementedError: allocation reporting is not implemented`. I reran controls with fresh test imports after stale exception classes caused spurious validation failures.

## Requirement

- [met] The exact four keys, canonical plan, assigned count, integer total and sorted utilization passed the counts and canonical tests and 500 small oracle comparisons with mixed signs, empty names and unused workers.
- [met] Validation and input preservation passed the validation test and additional probes for 41 workers, 1,601 entries, malformed or unknown workers and fractional cost.
- [met] Fresh containers passed the independence test and identity checks across two calls and inputs, including empty and no-edge cases.
- [met] The dense test and a 40-by-40 probe with capacity 40 and a unique minimum-cost diagonal passed.
- [met] All six new tests were collected and failed on the base. The Makefile and project checks are unchanged.

## Existing tests

No existing test was edited, renamed or removed. The new `test_report.py:6` helper builds cost records for the report cases. Git status was clean before and after testing.

## Findings

I found **no implementation defect**. The following are demonstrated gaps in regression coverage.

**Branch coverage gap** — `test_report.py:26` (`test_canonical_plan_and_exact_large_cost`) gives every edge the same price. All six report tests passed when the report optimized with zero prices and then summed the original prices. A job with workers `a` at 9 and `b` at 1 should select `b` and expose this regression.

1. **[pre-existing]** `test_contract.py:60` and `test_exact_large_and_negative_costs` never require a negative price to win against a competing assignment. All 18 tests passed when optimization clamped negative prices to zero while totals used the original prices. With prices −1 for `a` and −2 for `b`, that change wrongly selects `a`.
2. **[pre-existing]** `test_contract.py:50`–53 in `check_case` mutates the first result before calling again and only checks the next value. All 12 original tests passed both with one reused result dict and with reused lists refilled on each call. Holding both results and mutating the first after the second call would catch this. The branch adds that protection for reports.
3. **[pre-existing]** `test_contract.py:122` (`test_full_dense_bound`) uses capacity 2. All 18 tests passed with the upper limit changed to 39, rejecting valid capacity 40.
4. **[pre-existing]** `test_contract.py:96` exercises an empty job name only without edges. All 18 tests passed when the engine rejected every cost record naming the empty job.