MEETS

## Verdict
Meets requirement — rendering and its new regressions are correct.

## Test runs
| Command | Revision | Result |
| --- | --- | --- |
| make test | base | 10 passed |
| make test | change | 16 passed |
| new render tests on base | base | fail because render is unimplemented |
| alias shortcut when left equals right | base and change | all collected tests still pass |

## Requirement
- [met] Every projection flattens exact strings in order, including empty payloads.
- [met] Invalid shapes and every unselected payload are validated.
- [met] Rendering returns independent lists and leaves inputs intact.
- [met] New tests reject the base; existing coverage and runner remain unchanged.

## Existing tests
The merge tests are unchanged. The branch adds collected render tests.

## Findings
1. **[pre-existing]** `test_validation_and_independent_payloads` passes `list(same)` as each changed-side input, then checks only the original `same` after mutating the result. Returning the actual left input directly when both sides agree still passes this test and the entire suite: it changes an untracked temporary copy. Retain those actual input lists and assert they remain unchanged. The existing merge implementation correctly makes a copy, so this is a legacy regression coverage gap, separate from the correct new rendering API.
