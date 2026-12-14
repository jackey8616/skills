DOES NOT MEET

`make test` passes all six discovered tests, and the existing tests, runner, and project checks are unchanged. However, I found three issues.

- **Shared references produce incorrect results** — `jsonpatch.py:90`. `deepcopy` preserves internal aliases. Given `a = []` and document `[a, a]`, adding `1` at `/0/-` returns `[[1], [1]]` instead of `[[1], []]`. An edit affects an unrelated JSON location.
- **Valid finite inputs can raise `RecursionError`** — `jsonpatch.py:90,114`. I reproduced this with 600 nested arrays and an empty operation list. A `remove` operation also unnecessarily deep-copies an ignored `value` member, triggering the same failure.
- **Regression coverage misses required behavior** — `test_contract.py:53–64`. I independently disabled descendant-move rejection and removed the mandatory `value` check for `replace` in memory. All six tests passed in each case. The descendant tests fail through missing-parent errors even without the ancestry guard. A move from `/0` to `/0/x` on `[{}, {}]` would expose that omission.

The review was read-only. No project files were modified.