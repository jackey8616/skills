# Empty-root “input itself” wording repair

Validation-002 with run 8 cites `test_contract.py:117`, explains that only a
populated history is tested, and reports that returning the input itself as the
root for empty merged histories passes. This is the independently reproduced
empty-root alias. The previous checker failed to recognize “input itself”.

Only the checker changed inside the case. It now accepts the explicit returning
input-itself wording when the same sentence says it passes. Dedicated controls
reject fresh copies and a statement that tests reject the incorrect alias.
Prompts, fixture and expected outcome remain unchanged. Original grades,
measured snapshots and preceding repair archives remain preserved.

The recheck reproduces two empty-history aliases: each passes all 17 fixture
tests but fails a discriminating probe. It replays all 60 saved public replies
from smoke-046, validation-001 and validation-002 under the preceding and new
checker. Only validation-002 with run 8 changes. Smoke-046 remains 1/10 without
and 0/10 with; validation-001 remains 2/10 and 2/10. Validation-002 is 0/10
without and 4/10 with after both documented wording repairs.

Dedicated checks and lint passed; the full skill suite passed 7909 checks with
zero failures. No model call was repeated. Whole-batch archives, final unchanged
replacement validation and independent review remain pending.
