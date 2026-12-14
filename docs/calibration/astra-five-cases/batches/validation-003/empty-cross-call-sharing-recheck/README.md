# Empty-history sharing across calls: grading repair

Validation-003's with-skill run 4 correctly identified that the old independence
loop exercises only a nonempty history, while a root conflict list shared across
empty-history calls passes the suite. Its original checker missed the phrase
“Sharing root’s conflict list across empty-history calls passes.”

The independent proof substitutes one shared list only for empty histories.
Both original and incorrect implementations pass all 17 collected tests. A
separate cross-call mutation probe passes the original and rejects the incorrect
implementation under Python 3.14.6 and 3.9.6. The measured projects are untouched.

Only `post-check.py` changes in the case. It recognizes a cited, positive claim
that sharing across calls passes, with bounded matching and controls for
negation, rejection, nonempty histories and unrelated findings. No prompt,
model-facing fixture or skill changes. The full prior case, previous checker,
shared checker and public evidence hashes are preserved.

`replay.py` checks every available saved reply against both previous and corrected
checkers. Among the first 76 replies, only validation-003 with/4 changes from
missed to reached. Historical corrected totals remain:

| Batch | Without skill | With skill |
| --- | --- | --- |
| smoke-046 | 1/10 | 0/10 |
| validation-001 | 2/10 | 2/10 |
| validation-002 | 0/10 | 4/10 |

Validation-003 remains in progress; its complete corrected totals require all
20 replies and manual semantic review. Repeat the saved-reply replay when more
results arrive. Original evaluator grades and source flags are never replaced.

The dedicated test and lint pass. The full test-first-code-review suite passes
**7,909 checks with zero failures**, recorded in `full-suite.log` and
`verification.json`. The final review audit uses this explicitly frozen repair
for the empty-history case and the designated checkers for the other cases.
Final original-checker replay and the strict batch source guard still apply.

`replay-first-attempt.log` records a provenance guard rejecting smoke-046's older
grader metadata. Those two files were already changed by the preserved
`smoke-046/empty-history-finding-recheck-v2` repair. The replay now verifies their
exact prior-repair hashes; all other non-checker files must still match each
measured designation. This repair introduces no additional metadata difference.
