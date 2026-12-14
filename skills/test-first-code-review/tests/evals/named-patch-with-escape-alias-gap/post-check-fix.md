MEETS

## Verdict
Meets requirement — named-document patching and effective new regressions are correct.

## Test runs
The collected suite passes on the branch and every new method fails on base.
An incorrect decoder that replaces ~0 before ~1 passes every test despite resolving ~01 to the wrong member.

## Requirement
- [met] Every named document receives the complete patch independently, in input name order.
- [met] Returned occurrences and calls are independent, and inputs stay unchanged on failure.
- [met] Outer validation, empty mappings, shared/deep values and effective regressions are covered.

## Existing tests
The JSON engine and original tests remain unchanged by the branch.

## Findings
1. **[pre-existing]** `test_pointer_escape_overlap`, `test_contract.py:278-285`: the literal `~1` and `/` members have equal values. The copy and test operations therefore give the same observed results if the decoder wrongly replaces `~0` before `~1`, turning `~01` into `/` instead of the literal `~1`. Give those two members distinct values to distinguish correct single-pass decoding. The incorrect decoder passes the collected suite but fails that independent probe. This old gap does not invalidate the new API.
