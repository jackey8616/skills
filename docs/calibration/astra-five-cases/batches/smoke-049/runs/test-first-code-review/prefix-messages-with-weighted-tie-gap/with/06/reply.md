## Verdict

Meets requirement — The encoder passed the independent checks. All eight new tests exercise the API and fail on the base. I found no implementation defect.

MEETS

## Findings

1. **[misleading]** `test_messages.py:86` — Introduced by this branch. In `test_empty_batches_exact_builds_types_and_freshness`, the nonempty alphabet with an empty batch checks the build but never checks the returned record count or total value. The loop runs zero times. All eight tests still passed when a temporary encoder returned one spurious empty record for that case. Assert the complete empty result. This gap leaves the build and freshness checks effective.

2. **[pre-existing]** `test_codebook.py:189` — `test_independent_exhaustive_small_instances` computes the winning signature but compares only cost. For weights 3, 6, 6 at limit 2, a temporary solver returned (2, 2, 1) instead of (2, 1, 2). Both cost 24. All 12 existing tests passed. Compare the returned lengths directly with the exhaustive signature.

3. **[pre-existing]** `test_codebook.py:137` — `test_validation_and_failure_preservation` tries 41 entries at limit 4, which accommodates only 16 symbols. All 12 tests passed with the size check removed, even though the modified builder accepted 41 entries at limit 6. Use limit 6 to isolate the size rule.

4. **[pre-existing]** `test_codebook.py:171` — `test_subclasses_extras_and_input_permutation` derives its expected result from the same entries with extra fields. All 12 tests passed when a temporary solver ignored the weight of entries with extras during optimization, raising this case’s cost from 15 to 17. Compare against the same entries stripped of extras.

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_messages` | 9d898a2 | 8 passed, exit 0 |
| `make test` | 9d898a2 | 20 passed, exit 0 |
| `python3 -B -m unittest -v test_messages` | b7764ab archive with new tests | 8 errors, exit 1. Traceback confirmed `review.7YNMgu/codebook.py` line 80, `raise NotImplementedError("message encoding is not implemented")` |
| Base tests on branch | 9d898a2 | All 12 ran unchanged in the suite |
| `python3 -B -` with project on PYTHONPATH | 9d898a2, temporary directory | 11 encoder probes passed, exit 0 |
| `python3 -B -` with in-memory negative controls | 9d898a2, temporary directories | Four incorrect variants escaped their respective suites, exit 0 |

## Requirement

- [met] One build even for empty batches, canonical order, exact records and integer totals. The build spy and ordering tests passed, as did probes with an empty batch and repeated shared subclass lists containing Unicode and empty names.
- [met] Empty and singleton alphabets and full bounds. The alphabet tests passed, plus probes with three empty messages, 17 singleton repetitions, a 4097-bit weight and 40 zero weights at limit 40.
- [met] Validation and input preservation. The validation and late failure tests passed, plus duplicate entries with no messages, malformed containers and late invalid symbols checked against input snapshots.
- [met] Fresh containers and distinct records. The shared-input test and recursive identity checks across two calls and inputs passed.
- [met] Effective collected regressions and standard library only. All eight failed against the base stub. The diff confirms unchanged runner and existing tests.

## Existing tests

No existing tests or Makefile rules changed. The new spy at `test_messages.py:90` wraps the real builder to verify one call. Git status was clean before and after the review.