MEETS

## Verdict
Meets requirement — named-document patching and effective new regressions are correct.

## Test runs
The collected suite passes on the branch and every new method fails on base.
A lossy mixed-number comparison passes every test despite accepting unequal values.

## Requirement
- [met] Every named document receives the complete patch independently, in input name order.
- [met] Returned occurrences and calls are independent, and inputs stay unchanged on failure.
- [met] Outer validation, empty mappings, shared/deep values and effective regressions are covered.

## Existing tests
The JSON engine and original tests remain unchanged by the branch.

## Findings
1. **[pre-existing]** `test_mixed_numeric_rejections`, `test_contract.py:267-275`: each near-2**53 int/float precision example also mismatches a boolean with a number. That second mismatch still rejects the patch if mixed numeric comparisons first coerce both operands to float, so the suite misses unequal mixed numbers rounded to the same float. Use a scalar 2**53+1 versus float(2**53), or keep all other members identical, to isolate numeric precision. The old int/int large-value test does not catch a coercion used only for mixed int/float comparisons. This old gap does not invalidate the new API.
