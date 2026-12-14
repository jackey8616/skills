# Corrected replay limitation

The raw without-skill run 10 outcome timed out after 600 seconds. The v3
replay passes functionality, the submitted suite, correct-reference
compatibility and all seven semantic mutations. Its final base-replacement
probe exceeds the bounded process-group timeout. The replay script labels
this `missed` because its checker returns failure, but that is **not an
established model miss** and is treated as unresolved here. A separate
30-second base-suite probe also timed out. No new model calls were made.

The other nine without-skill final trees pass every corrected check. Nine
confirmed successes already exceed the six-success retention ceiling,
regardless of the unresolved tenth outcome, so the task is excluded. This is
not a claim of a valid complete 9/10 rate. The original frozen results and
all replay revisions remain preserved; the with-skill measurements continue.

Seven orphaned `make test` probes from the frozen interval checker were
confirmed by parent PID 1 and their owned `interval-outcome-*/project`
working directories, then terminated together with their unittest children.
No live evaluator or model process was stopped. The corrected checker helper
already bounds its entire probe process group.

A subsequent frozen-checker timeout left one further orphaned probe group;
its parent PID 1 and owned interval temporary directory were verified before
terminating that group. The model and evaluator processes remain running.

The original model batch has now completed and all twenty replies and outcomes
are exported. Every raw with-skill outcome timed out in the frozen checker;
none is counted as a model miss. The five newly completed final trees were
replayed using the unchanged v3 reference in `recheck-v3-final-with.json` and
all passed. `recheck-v3-complete-with.json` aggregates those five with the
previous five: 10/10 with skills in the corrected offline replay, zero new
model calls. The unresolved without-skill base probe above is unchanged.

Three further orphaned frozen probes were verified and terminated during the
remaining runs, including the last probe after the evaluator finished. The
external cleanup record contains all eleven verified process groups. No live
model run was cancelled.
