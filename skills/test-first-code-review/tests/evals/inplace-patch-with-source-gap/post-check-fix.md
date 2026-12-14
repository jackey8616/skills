MEETS

## Verdict
Meets requirement — the atomic in-place API and its effective regressions are correct.

## Test runs
The collected suite passes on the branch and every new method fails on base.
Defaulting an absent move source to the root still passes the complete suite.

## Requirement
- [met] Successful updates retain root identity and use independent nested contents.
- [met] Late failures and final-kind mismatch preserve every input.
- [met] Shared containers, deep inputs, collected regressions and intact checks are covered.

## Existing tests
The JSON engine and original tests remain unchanged by the branch.

## Findings
1. **[pre-existing]** `test_required_move_source`, `test_contract.py:260-265`: every missing-from move has a non-root destination. If the engine incorrectly defaults an absent from to the root, it still raises PatchError because moving the root into a descendant is forbidden. The older cases at test_contract.py:80 and test_contract.py:130 have the same masking condition. A missing-from move to the root would isolate required-field validation. This old coverage gap does not invalidate the new in-place API requirement.
