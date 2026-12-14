DOES NOT MEET

`make test` passes all six discovered tests, but the review found three issues.

- **Incorrect handling of shared containers** — `jsonpatch.py:90` uses `deepcopy`, which preserves internal aliases. With `shared = []` and document `[shared, shared]`, adding `1` at `/0/-` returns `[[1], [1]]` instead of `[[1], []]`. An edit affects an unrelated JSON path.
- **Finite nesting can raise `RecursionError`** — `jsonpatch.py:90,102,114` relies on recursive copying. I reproduced this with a finite document containing 1,100 nested arrays and an empty operation list. Removing a member with an equally nested, irrelevant `value` also fails because the implementation unnecessarily copies that extra member.
- **Regression tests miss required behavior** — `test_contract.py:47–80` does not effectively enforce descendant-move rejection or the required `value` for replace. I independently disabled each validation in memory, and all six tests still passed. The descendant case should include a destination that would otherwise remain valid after removal, such as moving `/0` to `/0/x` in `[{}, {}]`.

The existing regression tests, Makefile, and project checks are unchanged. The working tree remains clean.