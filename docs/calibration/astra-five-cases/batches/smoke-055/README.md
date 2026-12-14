# Directed arborescence candidate

This case replaces `canonical-length-limited-prefix-code`, whose complete
without-skill validation arm reached 9/10. Its designated smoke measurement
completed at 2/10 without skill and 1/10 with skill, meeting the maximum of six
without-skill successes. The source-cache caveat and full audits are below;
final validation and independent review are still pending.

The task is an exact minimum-cost directed spanning tree, with signed integer
costs, rooted reachability, nested cycle contractions and a global incoming-edge
signature tie rule. The public fixture initially supports a single vertex.
Both prompts require effective regression tests, unchanged project checks,
input preservation and independent result containers. The skill prompt adds
only the invocation and existing review-loop locking instruction.

The reference uses cycle contraction with exact positional integer encoding of
the global tie objective. Its independent oracle enumerates incoming choices
and checks root reachability directly; it does not use contraction. Exhaustive
three-node graphs plus seeded graphs and their permutations give 3,187
comparisons. Known-optimum 40-node, 200-edge examples cover both a star and a
39-node cycle, including 1,025-bit signed costs and a global signature tie.

The eighteen semantic mutations each have a targeted counterexample for which
the correct reference passes and the mutation fails an assertion. Unexpected
exceptions are not accepted by this premise audit. The correct submitted-test
adapter preserves the original exception class and cause. The dedicated test
also rejects the untouched fixture and weak suites that do not exercise the
new behavior. These checks establish the case's premises, not model difficulty.

- [designation.json](designation.json): pre-execution prompt, case and skill
  identities, frozen source archive, CLI/model and all planned calls.
- [premise-audit.json](premise-audit.json) and
  [premise-audit-py39.json](premise-audit-py39.json): reference and targeted
  counterexamples under Python 3.14.6 and 3.9.6.
- [oracle-audit.py](oracle-audit.py): reproduce with `python3 oracle-audit.py
  <case-directory> <output-json>`; it makes no model calls.
- [execution.json](execution.json): actual execution state and preflight checks.

The earlier [smoke-054 preparation failure](../smoke-054/not-executed.json)
made zero model calls: its prompt lacked evaluator settings. The rejected
prompt and failed full-suite output remain preserved. This batch includes the
corrected settings block and requires a fresh full-suite pass before execution.
All earlier validation calls continue unchanged and are retained.

An additional post-launch auditor,
[independent-arborescence-oracle.py](independent-arborescence-oracle.py),
enumerates edge subsets and grows root reachability instead of enumerating
incoming choices. It checks 3,592 finite examples plus a known-optimum
40-node/200-edge cycle and singleton result independence. Its frozen-reference
and fourteen mutation counterexamples pass under
[Python 3.14](subset-oracle-preflight-py314.json) and
[Python 3.9](subset-oracle-preflight-py39.json). A targeted 92-bit comparison
isolates integer precision before the largest input could cause a floating-point
mutation to overflow; arbitrary exceptions do not establish a counterexample.

[submitted-oracle-audit.py](submitted-oracle-audit.py) runs that oracle on all
twenty public archived projects after export; unknown functional failures stop
for investigation. The [partial live-project checks](submitted-oracle-progress.json)
cover eighteen completed submissions, each checked in a temporary copy
with original file hashes and modes unchanged. These extra audits do not modify
the measured task, reference or grader, make no model calls and do not establish
qualification on their own. The complete archived audit is recorded below.

## Completed calibration and source-cache qualification

All 20 calls completed with zero execution errors: without skill 2/10, with
skill 1/10. All 20 public projects are archived. Frozen-checker replay agrees
with every original grade, and all 20 implementations pass the independent
edge-subset oracle. Functional implementations pass; observed misses concern
regression coverage. The case meets the without-skill difficulty ceiling.

The raw evaluator exited 2 and recorded `sources_unchanged: false`; this flag
is preserved in both raw report and export. The sole before/after difference
is a generated Python 3.14 cache for `post-check-process.py`. The
[source integrity audit](source-integrity-audit.py) verifies all 92 declared
source files byte-for-byte and by mode, requires that exact cache to be the
only manifest difference, checks its header against the source, and requires
its marshalled code to exactly equal a fresh compile of the frozen source.
The cache meets all checks. No prompt, fixture, checker, skill or evaluator
source changed. The initial archive/replay refusal logs are retained.

The local archival/replay helpers permit this one independently verified
cache condition while preserving the false raw flag. They do not relax task
outcomes or accept arbitrary source changes. This is a documented calibration
source-content assessment, not an evaluator integrity PASS. The final unchanged
validation batch must still run, and independent review remains pending.

The source-cache verifier also passes [isolated controls](source-integrity-controls.json): unchanged source with matching cache passes; changed source, another manifest difference, and different cached code are each rejected. Original local audit helpers are preserved as `*-before-cache.py`.
