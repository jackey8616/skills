# Independence-test omission wording repair

Validation-002 with-skill run 4 explicitly cites `test_contract.py:117` and
states that the independence test omits empty histories. That identifies the
selected original-test omission. Its separate empty-rejection and null-content
examples are not treated as proofs of aliasing. The previous checker required
alias wording or an independence adjective and rejected this equivalent finding.

Only `post-check.py` changed inside the case. The task, fixture, expected outcome
and prompts are unchanged. Frozen measured snapshots, original outcome files and
all previous rechecks remain unchanged. `previous-post-check.py` preserves the
previous checker; `case/` and `post-check.py` freeze the repaired checker and its
shared dependency, with hashes in `designation.json`.

The new acceptance requires a precise original-test citation and an explicit
independence test/check/loop omitting empty histories. Offline controls reject
negation, coverage claims, empty conflict lists, new tests and words split across
unrelated findings. Independent probes again demonstrate that two empty-history
aliases pass all 17 original-plus-new tests but fail discriminating probes.

The saved-reply replay covers all 20 smoke-046 and all 20 validation-001 replies,
plus 17 completed validation-002 replies. Only validation-002 with run 4 changes
from the preceding checker, from missed to reached. Smoke remains 1/10 without,
0/10 with; validation-001 remains 2/10 and 2/10. Validation-002 is incomplete:
0/10 without and 3/7 completed with. These are zero-call rechecks, not new model
measurements or final acceptance. Remaining replies require completion and audit.

The dedicated fixture/checker test and lint passed. The full skill suite passed
7909 checks with zero failures. `verification.json` links the retained full log.
Independent review remains pending; no review-loop PASS is claimed.
