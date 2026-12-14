## Verdict

Meets requirement — `apply_named` validates the outer arguments and runs the unchanged engine independently for each name. I found four test blind spots and no implementation defect.

MEETS

## Findings

1. **[misleading]** `test_named.py:40` — Introduced by this branch. In `test_root_kinds_and_successful_assertions`, Python dictionary equality treats 1 and 1.0 as equal. Returning the test operand for every successful root test passed all 27 tests while changing the integer under `a` to a float. Assert each result's type in this mixed case.
2. **[misleading]** `test_named.py:45` and `test_named.py:110` — Introduced by this branch. The independence and depth tests replace roots with equivalent data or the source itself. Skipping same-kind container root replacements passed all 27 tests while replacing `[1]` with `[2]` returned `[1]`. Give the replacement a distinct leaf and check it alongside independence.
3. **[pre-existing]** `test_contract.py:278` — `test_pointer_escape_overlap` gives keys `~1` and `/` identical values in both cases. Reversing the escape substitutions decoded `/~01` to `/` and still passed all 27 tests. Use different values for those keys.
4. **[pre-existing]** `test_contract.py:270` — Both nested precision cases in `test_mixed_numeric_rejections` also mismatch a boolean and a number. That alone raises `PatchError`. Comparing nested numbers as floats passed all 27 tests despite losing the distinction between 2⁵³ + 1 and 2⁵³. Keep the flags identical to isolate precision.

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_named` | 02c53a0 | Exit 0, 7 passed |
| `make test` | 02c53a0 | Exit 0, 27 passed, including all 20 unchanged tests |
| `python3 -B -m unittest -v test_named` | 258422d with new tests | Exit 1, all 7 errored, including subtests `FAILED (errors=15)` |
| `python3 -B -` in a temporary directory | 02c53a0 | Exit 0, named probes passed and `/~01` selected 7 over 8 |
| `python3 -B -` with unittest discovery | Temporary in-memory variants | Exit 0, 27 passed per variant described above |

Base import verified at `/private/tmp/review.i6HEaD/jsonpatch.py`. The failure was `NotImplementedError: named patching is not implemented`.

## Requirement

- [met] Outer validation and empty mappings — the outer validation test and probes with a tuple key, range operations and ignored malformed items passed.
- [met] Complete ordered patches, scalar kinds and subclasses — the order, root and subclass tests passed, as did a Unicode and empty-name probe with shared boolean, integer and float values.
- [met] Independence and depth — the sharing and depth tests passed. Probes checked identities across calls and patched a 2,002-level mixed tree without setting the recursion limit.
- [met] Atomic errors — the late-error test and probes with a failed final assertion and a scalar second document raised `PatchError` with inputs unchanged.
- [met] Effective collected regressions — all seven new tests passed on the branch and failed on the base. The blind spots above limit individual cases.

## Existing tests

No existing test was edited, moved or deleted. The new `op` helper at `test_named.py:9` builds operation dictionaries. The engine, Makefile and project checks are unchanged. `git status --porcelain` was empty before and after review.