## Verdict

MEETS

The branch implements `render` correctly. All six new regression tests pass on the branch and fail on the base. I found no implementation defects in either `render` or the existing `merge3` against `CONTRACT.md`.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_render` | `239cfb2` | 6 passed, exit 0 |
| `make test` | `239cfb2` | 16 passed, exit 0 |
| `python3 -B -m unittest -v test_render` | `14ce3f8` with new tests | All 6 errored, exit 1 |
| `PYTHONPATH="$repo" python3 -B -` in temporary directories | `239cfb2` | 19 additional probes passed, exit 0 |

The base run imported the extracted base implementation and produced:

```text
NotImplementedError: rendering is not implemented
FAILED (errors=36)
```

The error count includes subtests. No existing test changed, so the full suite included all ten original tests.

## Requirement

- **[met]** Exact ordered projection, opaque strings and empty inputs. Additional probes exercised all three sides with shared 180-string payloads, embedded line breaks and empty strings.
- **[met]** Validation of sides, containers, tags, arities and every payload. Additional probes confirmed `MergeError` and unchanged inputs, including malformed unselected alternatives.
- **[met]** Fresh, independent output and input preservation. Repeated calls and mutation probes confirmed independence.
- **[met]** Effective, collected regression tests that fail on base. Existing project checks remain intact.

## Existing tests

No existing tests, Makefile targets or project checks changed. The new `PretendTag` helper at `test_render.py:6` exercises invalid tag rejection.

## Findings

The following are specific coverage gaps demonstrated using temporary faulty implementations. Each affected test still exercises its primary behavior.

1. **[misleading] `test_render.py:54` — Introduced by this branch.** The unchanged-input assertion in `test_invalid_chunk_shapes` accepts a replaced tag because `PretendTag.__eq__` always returns true. Replacing the tag with `None` before raising `MergeError` passed all six new tests. Check tag identity separately.

2. **[misleading] `test_render.py:67` — Introduced by this branch.** `test_all_payloads_validated_even_if_unselected` checks only the exception for invalid `ok` payloads. Clearing the offending list before raising passed all six new tests. Retaining and comparing the input would catch this mutation.

3. **[misleading] `test_render.py:21` — Introduced by this branch.** `test_empty_chunks_and_payloads` checks equality alone. Returning the original empty input list passed all six new tests despite violating the freshness requirement. Check identity against the input and a second result.

4. **[pre-existing] `test_contract.py:150` — Predates this branch.** `test_validation_and_independent_payloads` retains only the base input when checking unchanged documents. Returning the left input directly as the `ok` payload for identical nonempty documents passed all ten original tests. Retaining and checking all three inputs would expose this aliasing defect.

These coverage gaps do not overturn the functional verdict. The actual implementation passed the corresponding independent probes.

**Workspace unchanged.** `git status --porcelain` was clean before and after the review.