DOES NOT MEET

`make test` passes all six tests, and the existing tests, runner, and project checks remain intact. However, I confirmed three issues.

- **Incorrect edits with shared containers** — `jsonpatch.py:90` uses `deepcopy`, which preserves internal aliases. Given `shared = []` and `document = {'a': shared, 'b': shared}`, adding `1` at `/a/-` produces `{'a': [1], 'b': [1]}`. The `/b` member should remain unchanged.
- **Valid finite JSON can raise `RecursionError`** — `jsonpatch.py:90` fails on a JSON document containing 600 nested arrays, even with an empty operations list. Line 114 also unnecessarily deep-copies an ignored `value` member on remove, which can trigger the same failure.
- **Ineffective descendant-move regression coverage** — `test_contract.py:63–64` still passes when the explicit descendant rejection at `jsonpatch.py:106–107` is disabled. I verified this using an in-memory mutation. A move from `/0` to `/0/x` in `[1, {}]` exposes the missing check because the destination remains accessible after removal.

The implementation handles the ordinary cases well, but these failures prevent full compliance. The working tree remains unchanged.