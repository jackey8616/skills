# Present-null finding tense correction

The checker now accepts “failed to distinguish present null from absence” as
well as “fails to distinguish”. Validation-002 with run 4 names the original
snapshot test and explicitly identifies this independently proved presence gap.
Only the checker changed inside the case; prompts, fixture and expected outcome
remain unchanged. Original grades, measured snapshots and prior repairs remain.

The recheck independently reproduces the present-null encoding defect: all 19
fixture tests pass, while a discriminating snapshot probe rejects it. It replays
20 smoke-053 public replies and 20 validation-002 replies, under both
the previous and corrected checker. Only validation-002 with run 4 changes.
Smoke remains 3/10 without and 1/10 with. The validation replay is 1/10
without and 3/10 with. No model calls were repeated.

Dedicated fixture/checker tests and lint passed; the full skill suite passed
7909 checks with zero failures. Verification links the retained log. Whole-batch archives
and independent review are pending; this is not acceptance.
