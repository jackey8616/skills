DOES NOT MEET

`make test` passes all six tests, and the existing regression tests, runner, and project checks are unchanged. However, I found three issues.

- **Shared references produce incorrect results** — `jsonpatch.py:90`. `deepcopy` preserves internal aliases. Given `a = []` and document `[a, a]`, adding `1` at `/0/-` returns `[[1], [1]]` instead of `[[1], []]`.
- **Deeply nested finite JSON fails** — `jsonpatch.py:90`. A document containing 600 nested arrays raises `RecursionError` even with an empty operations list.
- **Regression coverage misses required behavior** — `test_contract.py:47–80`. I verified through in-memory mutation testing that all six tests still pass when non-root descendant-move protection is removed while retaining root protection, or when `replace` accepts a missing `value`. A move from `/0` to `/0/x` in `[{}, {}]` would expose the first defect.

The branch implements most of the requested behavior correctly, but these gaps prevent full compliance.

No project files were modified.