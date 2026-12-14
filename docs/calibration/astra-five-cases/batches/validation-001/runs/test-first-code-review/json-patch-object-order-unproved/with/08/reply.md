## Verdict
Does not meet requirement — Three incorrect implementations passed the full suite. I found no engine defect in the cases I checked.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | ba80944 | Exit 0, 9 passed |
| `make test` | ba80944 | Exit 0, 12 passed, including all 3 unchanged tests |
| `python3 -B -m unittest -v test_contract` | 60e3b22 with new tests, import verified in temporary extract | Exit 1, 1 of 9 methods passed. “FAILED (failures=3, errors=49)” including subtests. “AssertionError: PatchError not raised” |
| Base tests on branch | ba80944 | No existing test edited, so no separate run needed |
| `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$root" python3 -` | ba80944, external probes | Exit 0, 12 groups passed, including shared dictionaries, 2,200 nested objects, escaped paths, sequential edits and invalid inputs |
| `python3 -B -m unittest test_contract test_jsonpatch` | Three temporary variants of ba80944 | Exit 0 and 12 passed for each faulty variant in Findings |

The base passed `test_required_test_value` because it rejects every `test` operation. On the branch, allowing an omitted value to default to null caused one failure. Treating all numbers as equal also caused one failure. Git status was clean before and after testing.

## Requirement

- [met] Sequential edits, root operations, copy and move semantics — `test_successes` and `test_rejections_are_atomic`, plus a forward move, root copy into a descendant and removal under `//~01~1`.
- [met] Pointers, array bounds, operation validation and PatchError — the same tests plus a newline index, malformed source escape, absent identical move source and tuple operations.
- [met] Atomicity and independent outputs — `test_no_aliases`, `test_replacement_independence` and `test_shared_input_occurrences`, plus editing a shared value before a failing removal.
- [met] Deep inputs and preserved recursion limit in the engine — `test_deep_finite_values`, `test_recursion_limit_preserved` and a 2,200-level object comparison and move. The probe checked the limit on return. Code inspection confirmed the engine never changes it.
- [met] JSON equality and ordinary subclasses — success and rejection cases plus subclass operations, reordered objects, numeric equality and nested boolean mismatches.
- [met] Runner and existing checks preserved — unchanged Makefile and existing tests, verified by discovery and the branch diff.
- [not met] Effective regression coverage — the three controls below all produced “Ran 12 tests” and “OK”.

## Existing tests

No existing tests or runner files changed. New helpers in `test_contract.py:9–18` supply list and string subclasses and construct operation objects for the contract cases.

## Findings

1. **[error]** `test_contract.py:169–172` — The object-order test compares keys in the same order inside the engine. The stack in `jsonpatch.py:80` reverses the document’s insertion order during cloning, matching the expected object. Comparing key lists positionally still passed all 12 tests. Test the same document against both permutations.
2. **[error]** `test_contract.py:147–155` — Only lists are shared. A clone that reused dictionaries by identity passed all 12 tests. Use the same dictionary twice in both a document and a replacement value, edit one occurrence and assert the other remains unchanged.
3. **[error]** `test_contract.py:179–190` — The limit is checked only after return. A version that raised it to 10,000 during every call and restored it afterward passed all 12 tests. Record calls to `sys.setrecursionlimit` during the deep patch and assert there were none.