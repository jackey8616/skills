# Validation 002

All 200 predesignated model calls have completed with zero execution errors. It contains
the now-retired prefix-code implementation case, whose twenty calls completed
at 9/10 without skill and 6/10 with skill, zero errors. All twenty public projects
were independently checked and their frozen grades replayed. The case exceeds
the without-skill ceiling; its earlier 5/10 smoke result is not substituted.

All 100 review replies are now manually audited and agree with verified saved-
reply replay under the documented grading-only wording repairs. Corrected
without/with totals, each out of ten, are batch index 4/3, empty history 0/4,
single absence 1/3, object order 5/5 and required value 0/9.
`review-semantic-audit.json` preserves each judgment and public-reply hash.
`review-project-progress.json` verifies all 100 public review projects exactly
match their frozen branch fixture files and modes. No private model traces
were inspected and no model calls were repeated for grading repairs.

All 200 public projects are exported and archived. `implementation-probes.py`
and `prefix-audit.py` checked all 100 implementation projects, and
`review-project-audit.py` verified all 100 archived review projects.
The full frozen-checker `replay.py` reproduces all 200 original grades.
`complete-audit.py` binds the final source assessment, all archives, all independent
implementation checks and all manual review judgments in `completed-audit.json`.
The preservation audit is complete; validation remains failed.
All original scores, completed and rejected runs, wording-repair archives and
public artifacts remain preserved. This failed set cannot qualify the replacement
set being measured separately in validation-003. Independent review is pending.


## Malformed-patch diagnostic grading repair

The frozen merged-history reference does not preserve the supplied patch engine's
diagnostic for non-list operations. The separate [repair and replay](../validation-002/malformed-patch-diagnostic-recheck/README.md) corrects only grading and retains every original result. Its current case identity is `6346c395eed5db76567c117dcb25aa87b42713b5230724a633d52bae966f93b6`. Original frozen-grade replay is still required and must not be replaced by corrected grades.

## Preserved final source difference

`source-spot-check.json` verifies all 272 declared files and records one added
`canonical-length-limited-prefix-code/__pycache__/post-check-process.cpython-314.pyc`.
Its timestamp/size header and marshaled code exactly match a fresh compile of the
unchanged helper. The cache is preserved. This observation does not make the
source manifest unchanged or qualify the batch: the evaluator's final flag is
**false**, preserved in `results.json`. The final `source-integrity-audit.json`
verifies the sole generated cache against the frozen source. Five isolated
positive/negative controls pass. Local archive/replay helpers invoke that narrow
assessment and retain the limitation; validation-003 keeps its strict true-flag guard. This batch
already fails the difficulty ceiling independently of the source difference.
