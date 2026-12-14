## Verdict

Meets requirement

MEETS

All six new tests distinguish the branch from the base. I found no implementation defect in `render` or `merge3`. The tests have the coverage limits described below.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_render` | ffd0cba | Exit 0, 6 passed |
| `make test` | ffd0cba | Exit 0, 16 passed |
| `python3 -B -m unittest -v test_render` | cd9ee5f with new tests, verified import from archive | Exit 1, 0/6 passed, `FAILED (errors=35)` including subtests. `NotImplementedError: rendering is not implemented` |
| Base tests on branch | ffd0cba | All 10 passed in discovery. No existing tests changed. |
| `python3 -B -` in temporary directories with project on `PYTHONPATH` | ffd0cba | Exit 0, render probes passed. Three deliberately faulty variants each passed 16/16. A fourth that cleared every invalid merge list caused 6 failures. |

## Requirement

- [met] Ordered projections, exact strings and empty inputs passed `test_every_projection_and_opaque_lines` and `test_empty_chunks_and_payloads`. Probes covered all sides with shared payloads, embedded newlines, empty strings and adjacent ok chunks.
- [met] Invalid sides, shapes, tags, arities and unselected payloads raised `MergeError` in the three validation tests and probes with a trailing space in the side, a tuple outer container and malformed chunks after valid ones.
- [met] Fresh output and input preservation passed `test_independent_output` and probes that cleared one result, checked repeated empty results and compared inputs with snapshots after late failures.
- [met] The new tests were collected and failed on base. The diff preserves existing tests, Makefile and project checks. Git status was clean before and after testing.

## Existing tests

No existing test, helper or runner changed.

## Findings

1. **[pre-existing]** `test_contract.py:130` — `test_validation_and_independent_payloads` skips the rejected argument when checking for mutation. Truncating an oversized right input to 160 elements before re-raising `MergeError` passed all 16 tests.
2. **[pre-existing]** `test_merge_text.py:7` — `test_unchanged_document` checks equality only. The identity checks at `test_contract.py:140` use a conflict case. Returning the original base list as the ok payload for unchanged nonempty documents passed all 16 tests.

**Branch coverage limit.** `test_render.py:29` through `test_render.py:50` check exceptions without checking the inputs afterward. Clearing the outer list on `MergeError` still passed all 16 tests. The actual implementation preserved inputs in the independent failure probes.