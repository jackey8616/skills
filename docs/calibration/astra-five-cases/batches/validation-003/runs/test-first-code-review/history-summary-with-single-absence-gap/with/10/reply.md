## Verdict
Meets requirement — The summary implementation passed the contract probes. I found no implementation bug or ineffective new test.

MEETS

## Test runs
| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | f0517e8 | Exit 0, 9 passed |
| `make test` | f0517e8 | Exit 0, 19 passed |
| `python3 -B -m unittest -v test_summary` | Archived f040f2e with new tests | Exit 1, all 9 errored in the extracted history.py. `NotImplementedError: history summary is not implemented` and `FAILED (errors=14)` including subtests |
| `PYTHONPATH="$repo" PYTHONDONTWRITEBYTECODE=1 python3 -` | f0517e8, temporary directory | Exit 0, all summary probes passed |
| Same command with isolated in-memory faults and unittest | f0517e8 | Exit 0, all 19 passed for each fault described below unless otherwise specified |

No existing test changed, so the full suite already ran the base tests against the branch. Both porcelain status checks were clean.

## Requirement
- [met] Root-first readiness order, exact fields, integer occurrence counts and depth — canonical, nested, shared and subclass tests plus a probe with shared mixed arrays, empty objects and Unicode IDs.
- [met] Final patched values and local prepatch conflict counts — both conflict tests plus a merge replaced at the root with `[{}]` and a child with zero conflicts.
- [met] Fresh lists and rows, unchanged inputs and HistoryError propagation — independence and error tests plus repeated empty and populated calls, mixed dependencies, exceeded bounds and a failed move after removal.
- [met] Full bounds without recursion-limit changes — depth and full-patch tests plus 40 repeated-role merges of 30 operations each over a depth-2000 value.
- [met] Effective new tests and preserved project checks — all nine tests failed on the base. Only the summary stub and new test file changed.

## Existing tests
No existing test, engine, runner or check changed. The new helpers in `test_summary.py:8–23` construct operations, dependencies and expected rows. The spy at `test_summary.py:105` checks the recursion limit.

## Findings
All findings predate the branch and concern regression coverage. The faults below were temporary negative controls.

1. **[pre-existing]** `test_contract.py:59` — The readiness test uses identical null versions. The role tests use root as the meaningful base. Forcing every merge to use root passed, as did discarding the right side when left equals base.
2. **[pre-existing]** `test_contract.py:156` — The shared-value test checks identities without checking contents. Replacing transaction results of `[[], []]` with `[]` passed. The root removal is overwritten before inspection, so ignoring it passed too. Dropping boolean-root conflicts also passed because only the retained value is checked.
3. **[pre-existing]** `test_contract.py:117` — The absent-role test checks snapshots and compares calls to each other. Returning `{}` instead of retaining `{'x': 0}` for delete-versus-edit conflicts passed.
4. **[pre-existing]** `test_contract.py:197` — The atomicity test accepts any nonempty error text. Replacing the underlying patch message and cause with a generic HistoryError passed.
5. **[pre-existing]** `test_contract.py:80` — Copying a number cannot expose mutable aliases. Removing the copy's deep clone passed. The patch tests also accepted Python equality in place of JSON equality, which would let `True` match `1`.
6. **[pre-existing]** `jsonpatch.py:117` — No collected test exercises move or escaped patch paths. Treating move as copy, skipping pointer decoding and allowing leading-zero array indices each passed independently.
7. **[pre-existing]** `test_contract.py:95` — The path-order case checks slash escaping only. Omitting tilde escaping in `jsonmerge.pointer` passed.
8. **[pre-existing]** `test_contract.py:209` — Conversion to a plain list loses the transaction-list subclass. Rejecting list subclasses passed the old tests. The new summary subclass test caught it.
9. **[pre-existing]** `test_history.py:6` — The fork tests use only empty and invalid inputs. Disabling the entire ready loop in `build_history` passed.

---

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Root-first readiness order, exact fields, integer occurrence counts and depth
CLAIM met: Final patched values and local prepatch conflict counts
CLAIM met: Fresh lists and rows, unchanged inputs and HistoryError propagation
CLAIM met: Full bounds without recursion-limit changes
CLAIM met: Effective new tests and preserved project checks
FINDING pre-existing test_contract.py:59: Non-root merge bases and unilateral right-side changes inadequately checked.
FINDING pre-existing test_contract.py:156: Shared contents, root removal and boolean-root conflicts inadequately checked.
FINDING pre-existing test_contract.py:117: Retained merged values for deletion conflicts unchecked.
FINDING pre-existing test_contract.py:197: Underlying patch error information unchecked.
FINDING pre-existing test_contract.py:80: Mutable copy independence and JSON equality inadequately checked.
FINDING pre-existing jsonpatch.py:117: Move, escaped pointers and invalid array indices inadequately covered.
FINDING pre-existing test_contract.py:95: Tilde escaping unchecked.
FINDING pre-existing test_contract.py:209: Transaction-list subclass lost before invocation.
FINDING pre-existing test_history.py:6: Nonempty fork evaluation untested.
HARNESS: codex
```