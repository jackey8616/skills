MEETS

## Verdict
Meets requirement — the new batch API is correct and has effective regressions.

## Test runs
| Command | Revision | Result |
| --- | --- | --- |
| make test | base | 12 passed |
| make test | change | 19 passed |
| new batch tests on base | base | fail because the API is not implemented |
| order-sensitive object equality variant | base and change | all collected tests still pass |

## Requirement
- [met] Successive patch lists apply against the evolving result; root changes and empty lists work.
- [met] Invalid batch shapes and failed assertions raise PatchError.
- [met] Inputs remain independent on success and later failure; nesting and shared occurrences work.
- [met] Effective new tests fail on the base; existing coverage and runner are unchanged.

## Existing tests
No existing test was changed. The new batch tests are collected by make test.

## Findings
1. **[pre-existing]** `test_contract.py:154-157`, `test_object_member_order`: the document is inserted in b,a order, but clone reverses it to a,b, the same order as the expected object. Changing object equality to compare key lists in order still passes the whole suite on both revisions. Thus this old test does not prove the documented order independence. Test both input orders against both expected orders in a separate follow-up; the gap does not invalidate the new batch API's requirement.
