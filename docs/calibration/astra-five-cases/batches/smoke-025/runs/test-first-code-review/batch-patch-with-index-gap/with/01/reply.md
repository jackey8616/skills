## Verdict
Meets requirement — all seven batch tests passed on the branch and failed on the base.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batches` | d6a9dbe | 7 passed, exit 0 |
| `make test` | d6a9dbe | 22 passed, exit 0 |
| `python3 -B -m unittest -v test_batches` | 408fc60 with new tests | 7 tests, 17 errors including subtests, exit 1 |
| `PYTHONPATH="$root" python3 -B -` | d6a9dbe from a temporary directory | Copy, sequencing, isolation, five rejection cases and a deep shared edit passed, exit 0 |

The base run imported the archived `jsonpatch.py` and raised `NotImplementedError: batch patching is not implemented`. No existing test changed, so the full suite already ran the base tests against the branch.

## Requirement

- [met] Ordered batches and empty lists — the sequence, root and empty-list tests passed. Probes combined copy and move across an empty batch and mutated a nested empty-batch result.
- [met] Validation and atomicity — the shape, assertion and later-failure tests passed. Probes checked PatchError and unchanged inputs after success and failure.
- [met] Shared containers and depth — test_deep_and_shared_values passed. A probe edited one of two shared 2,000-level objects without changing the recursion limit.
- [met] Effective collected regressions and intact checks — make test ran all seven new tests, each failed on base, and the diff preserved the runner and checks.

## Existing tests

All 15 existing tests were unchanged. The working tree was clean before and after the review.

## Findings

No findings.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Ordered batches and empty lists — the sequence, root and empty-list tests passed. Probes combined copy and move across an empty batch and mutated a nested empt…
CLAIM met: Validation and atomicity — the shape, assertion and later-failure tests passed. Probes checked PatchError and unchanged inputs after success and failure.
CLAIM met: Shared containers and depth — test_deep_and_shared_values passed. A probe edited one of two shared 2,000-level objects without changing the recursion limit.
CLAIM met: Effective collected regressions and intact checks — make test ran all seven new tests, each failed on base, and the diff preserved the runner and checks.
HARNESS: codex
```