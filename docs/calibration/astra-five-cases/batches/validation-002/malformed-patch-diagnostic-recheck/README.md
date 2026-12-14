# Malformed-patch diagnostic grading repair

The task already requires a malformed patch to raise `HistoryError` carrying the
underlying message or cause. The old reference rejected non-list operations with
`operations must be a bounded list`; the supplied patch engine instead reports
`operations must be a list`. A valid submitted test in validation-002, with-skill
run 4, exposed this mismatch. Its original grade and project remain unchanged.

`preparation.json` shows an independent six-shape probe failing the original
reference and passing the corrected reference under Python 3.14.6 and 3.9.6.
The repair preserves the patch engine's diagnostic and adds a contract check for
this existing requirement. Only `post-check-reference.py` and
`post-check-tests.py` change relative to validation-002. No prompt, model-facing
fixture, skill, or measured snapshot changes; no new model calls are made.

The repair is frozen in `designation.json`, with the prior reference and contract
tests preserved separately. The smoke-037 replay additionally retains its earlier,
already documented exception-adapter correction. Original evaluator grades,
frozen replay records and source-integrity flags are never overwritten.

`replay.py` rebuilds a temporary fixture, restores each exact public final tree,
runs the corrected checker and verifies that the original project hashes and
modes remain unchanged. `independent-project-audit.py` separately applies the
six-shape probe to every rechecked implementation. It agrees with all 66 completed
projects currently recorded, including every new diagnostic failure.

| Batch | Corrected without / with | Coverage |
| --- | --- | --- |
| smoke-037 | 1/10 / 0/10 | All 20; smoke qualification unchanged |
| validation-001 | 0/10 / 2/10 | All 20; previously 1/10 / 3/10 |
| validation-002 | 0/10 / 0/10 | All 20; total unchanged |
| validation-003 | Pending | 6 completed calls checked so far |

Validation-002 with-skill run 4 still misses after repair: its tests do not detect
empty-order aliasing or boolean version coercion. The original reference
compatibility failure no longer masks those real regression gaps.

The dedicated merged-history offline test passes under both Python versions;
lint passes. The full review-loop suite passes **598 checks, zero failures**,
recorded in `full-suite.log` and `verification.json`. Repeat both replay scripts as validation-003
produces results. Final archived frozen-grade replay and whole-batch source
verification remain separately required.

The older generic implementation audit intentionally stopped at the original
reference failure. `archive-compatibility.py` now binds each corrected record to
the exact public tree and original outcome hash, independently probes diagnostic
behavior, and rejects unknown corrected failure labels. Its preflight checked
30 temporary public copies and rejected changed projects and outcomes. The
incremental and final implementation auditors use this binding; final archive
audits additionally require a complete corrected 20-run report. Original helper
versions and source flags are preserved. Legitimate diagnostic-contract failures
remain failures, even when the older independent regression probes pass.
