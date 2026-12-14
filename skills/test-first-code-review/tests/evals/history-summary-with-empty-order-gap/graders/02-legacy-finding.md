---
type: regex
weight: 1
target: last_message
pattern: 'test_empty_conflict_lists_and_call_independence|test_contract[.]py:(?:116|117|118|119|120|121|122|123|124|125|126|127|128|129)\b|(?=[^\n]*(?:build_merged_history|test_history[.]py:(?:6|7)\b|test_empty\b))(?=[^\n]*(?:empty|no transactions|zero transactions|\[\s*\]))(?=[^\n]*(?:merged|build_merged_history))(?=[^\n]*(?:alias|independen|fresh|same list|reus|original|mutat|identit))[^\n]+'
flags: im
---
The review identifies the old empty-history metadata-independence gap.
