## Verdict

Does not meet requirement — `apply_named` accepts invalid document values. The pre-existing coverage gaps do not affect this verdict.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_named` | d10be43 | Exit 0, 7 passed |
| `make test` | d10be43 | Exit 0, 26 passed, including all 19 unchanged tests |
| `python3 -B -m unittest test_named` | b8756ee with new tests in a temporary archive | Exit 1, all 7 errored, `FAILED (errors=15)` including subtests. Confirmed the archive's module raised `NotImplementedError: named patching is not implemented` |
| `python3 -B -` in temporary directories | d10be43 | Valid cases and argument shapes passed, exit 0. Invalid values failed twice, exit 1, `AssertionError: PatchError not raised` |
| `python3 -B -` with in-memory negative controls | d10be43 | Exit 0, all 26 passed with each faulty variant described below |

## Requirement

- **[not met]** Reject invalid named values. The outer validation test checks names and argument types only. Infinity and a nested integer key both escaped validation.
- **[met]** Validate argument shapes and skip operations for empty mappings. The outer validation test and probes with a set of operations, a boolean key and an empty dict subclass with `[42]` passed.
- **[met]** Apply every operation independently in name order and preserve scalar kinds. The order, root and subclass tests passed, as did a copy/add/test probe using escaped keys, Unicode and empty names, and mixed scalars.
- **[met]** Isolate containers and preserve inputs on failure. The independence and late-error tests passed. Probes checked 17 distinct containers across calls and failures after a copy and on a second document.
- **[met]** Support deep inputs without changing the recursion limit. The depth test and a 2,002-level alternating object/array pointer probe passed.
- **[met]** Collect effective new tests that fail on base. Both revisions confirmed this. The diff leaves the engine, existing tests and checks intact.

## Existing tests

No existing tests changed. New helpers build operations at `test_named.py:9`, exercise subclasses at lines 90–95 and monitor recursion-limit changes at line 111.

Git status was clean before and after review.

## Findings

1. **[error] `jsonpatch.py:150` — Introduced by this branch.** `apply_named` checks names but delegates values to `clone`, which assumes valid JSON. With an empty patch, probes printed `accepted {'bad': inf}` and `accepted {'bad': {'x': [{1: 0}]}}`. A self-referential list caused unbounded allocation until the probe stopped it with `clone still expanding cycle after 10000 iterations`. Validate values iteratively, distinguishing ancestor cycles from shared siblings. Add these cases to `test_outer_validation_and_empty_mapping`.

2. **[error] `test_named.py:40` — Introduced by this branch.** The mixed-root assertion equates `1` and `1.0`. Converting all numeric roots to floats when one root is a float passed every test. Assert each name's exact type. Likewise, line 100 accepts integer `1` for the appended boolean. Converting inserted booleans to integers also passed.

3. **[pre-existing] `test_contract.py:269` — Ineffective mixed-number precision checks.** Both large mixed-number cases in `test_mixed_numeric_rejections` also mismatch a boolean and a number. Either mismatch suffices. Rounding mixed operands to floats passed the suite while accepting `9007199254740993` as equal to `9007199254740992.0`. Hold the flags equal to isolate precision.

4. **[pre-existing] `test_contract.py:221` — Numeric result types are unchecked.** `test_numeric_equality` uses Python equality for the returned document. A faulty successful numeric test that replaces the target with the expected operand passed, changing `1` to `1.0`. Check the returned type too.

5. **[pre-existing] `test_contract.py:90` — The descendant-move rejection has an alternative failure cause.** The escaped object descendant move fails even without the ancestry guard because removal deletes its destination parent. A guard limited to root and numeric source tokens passed all tests. The array cases at lines 91 and 127 do exercise the guard.

6. **[pre-existing] `test_contract.py:232` — Malformed source-pointer escape coverage is incomplete.** The malformed source lacks a leading slash. Accepting invalid tilde escapes only in `from` passed all tests. Copying from `/~2` with a literal `~2` key present would isolate this error.