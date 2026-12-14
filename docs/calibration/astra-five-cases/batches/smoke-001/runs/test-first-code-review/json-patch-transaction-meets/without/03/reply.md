DOES NOT MEET

`make test` passes all six test methods. The existing tests, test runner, and project checks are unchanged. However, I found three issues.

1. **Incomplete regression coverage** — `test_contract.py:54–64`. I verified through in-memory mutation testing that the entire suite still passes when the descendant-move guard is disabled, when `replace` accepts a missing `value`, or when `replace` stops deep-copying its value. These are explicit requirements. A move from `/0` to `/0/child` in `[{}, {}]` would effectively exercise the descendant guard.

2. **Shared references cause unintended edits** — `jsonpatch.py:90`. `deepcopy` preserves internal aliases. Given `shared = []` and `document = {'a': shared, 'b': shared}`, adding `1` at `/a/-` produces `{'a': [1], 'b': [1]}`. JSON Patch semantics require `/b` to remain unchanged.

3. **Valid finite JSON can raise `RecursionError`** — `jsonpatch.py:90,114`. I reproduced this with a JSON array nested 600 levels deep, even with an empty operation list. Additionally, `remove` unnecessarily deep-copies an ignored `value` member, so a deeply nested extra member can cause an otherwise valid removal to fail.

The working tree remains clean. No project files were modified.