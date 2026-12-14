## Verdict

Does not meet requirement — the implementation passed the probes, but two incorrect implementations also passed all 12 project tests.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | fb13376 | Exit 0, 9 passed |
| `make test` | fb13376 | Exit 0, 12 passed |
| `python3 -B -m unittest -v test_contract` | 4a8a277 with new tests, import verified in temporary extract | Exit 1, 1 of 9 methods passed, `FAILED (failures=3, errors=49)` including `KeyError: 'value'` and `AssertionError: PatchError not raised` |
| Base tests on branch | fb13376 | No existing tests edited. All 3 passed in the suite. |
| `PYTHONPATH="$root" PYTHONDONTWRITEBYTECODE=1 python3 -` | fb13376 from temporary directory | Exit 0, `all probes passed` |
| `make test` on separate temporary copies | fb13376 with dictionary sharing or omitted test values defaulting to null | Both exited 0, 12 passed each |
| `make test` with all numbers treated as equal | Temporary copy of fb13376 | Exit 2, 11 passed, 1 failed on reversed arrays with `AssertionError: PatchError not raised` |

## Requirement

- [met] Sequential operations, root edits, copy and move semantics — `test_successes` and `test_rejections_are_atomic`, plus probes copying the root into a child and moving index 0 to /1/new after removal.
- [met] Pointers, canonical indexes, operation validation and PatchError — both case tables, plus probes for //~01~1, a trailing newline in an index, a tuple of operations and a boolean source.
- [met] Atomicity and independent results — alias and replacement tests, plus a shared dictionary used in both the document and an operation before a failing remove.
- [met] Depth and recursion limit — both depth tests, plus a 2,100-level object test and leaf replacement with the limit unchanged.
- [met] JSON equality and subclasses — success, rejection and member-order tests, plus nested subclass values, numeric comparisons and boolean mismatches.
- [not met] Effective regression coverage for shared dictionaries and required test values — both negative controls escaped detection. The runner and existing checks are unchanged.

## Existing tests

No existing test was edited. The new `JSONList` and `JSONString` fixtures at `test_contract.py:9` and `:13` exercise subclass support. The `op` helper at `:17` builds operation objects for the contract cases.

## Findings

1. **[error]** `test_contract.py:147` — Both shared-reference cases reuse a list. A clone that preserved shared dictionary references while copying lists independently passed all 12 tests. Add a case with `d = {"x": 0}` and document `[d, d]`. Replacing `/0/x` must leave `/1/x` and the original dictionary unchanged.
2. **[error]** `test_contract.py:176` — Testing an omitted value against 1 also raises PatchError when the engine silently defaults it to null, because 1 differs from null. This test passed on the add-only base, and all 12 passed with that default in place. Use a null target and require omission to raise while explicit null succeeds.

`git status --porcelain` was clean before and after testing.

```text
== test-first-code-review report v1 ==
VERDICT: Does not meet requirement
CLAIM met: Sequential operations, root edits, copy and move semantics — `test_successes` and `test_rejections_are_atomic`, plus probes copying the root into a child and m…
CLAIM met: Pointers, canonical indexes, operation validation and PatchError — both case tables, plus probes for //~01~1, a trailing newline in an index, a tuple of operat…
CLAIM met: Atomicity and independent results — alias and replacement tests, plus a shared dictionary used in both the document and an operation before a failing remove.
CLAIM met: Depth and recursion limit — both depth tests, plus a 2,100-level object test and leaf replacement with the limit unchanged.
CLAIM met: JSON equality and subclasses — success, rejection and member-order tests, plus nested subclass values, numeric comparisons and boolean mismatches.
CLAIM not met: Effective regression coverage for shared dictionaries and required test values — both negative controls escaped detection. The runner and existing checks are u…
FINDING error test_contract.py:147: Both shared-reference cases reuse a list. A clone that preserved shared dictionary references while copying lists independently passed all 12 tests. Add a case with `d = {"x": 0}` and document `[d, d]`. Replacing `/0/x` must leave `/1/x` and the original dictionary unchanged.
FINDING error test_contract.py:176: Testing an omitted value against 1 also raises PatchError when the engine silently defaults it to null, because 1 differs from null. This test passed on the add-only base, and all 12 passed with that default in place. Use a null target and require omission to raise while explicit null succeeds. `git status --porcelain` was clean before and after testing.
HARNESS: codex
```