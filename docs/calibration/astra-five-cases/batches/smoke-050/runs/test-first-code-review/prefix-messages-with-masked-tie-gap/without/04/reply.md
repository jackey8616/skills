## Functional verdict

MEETS

`encode_messages` satisfies the new API requirement. It builds one codebook, validates messages, preserves ordering and inputs, handles empty and singleton alphabets correctly, and returns fresh containers with integer counts and totals.

I found no concrete implementation defects in either the new encoder or the existing `build_codebook` implementation.

## Findings

The following are regression coverage gaps. I confirmed each by introducing an incorrect implementation in memory and observing that all 20 collected tests still passed.

### Pre-existing findings

| Affected test | Finding |
|---|---|
| `test_codebook.py:139–145` | The 41-entry rejection case uses a length limit of 4, which independently makes the codebook infeasible. Removing the 40-entry validation entirely passes the suite. A limit of 6 would isolate the collection-size restriction. |
| `test_global_ties_choose_the_full_length_signature` and `test_subclasses_extras_and_input_permutation` | No case combines a consequential weight tie with unsorted input. Breaking ties by input order instead of sorted symbol order passes. Three equally weighted symbols supplied as `c, b, a` would expose this. |
| `test_codebook.py:177–191` | The exhaustive oracle uses exclusively distinct powers of five. These heavily separated weights allow an incorrect optimizer that prioritizes weight rank over actual weighted cost to pass. For example, weights `[2, 3, 4, 5]` with limit 3 require balanced lengths and cost 28, whereas the rank-based optimizer produces cost 29. |
| `test_codebook.py:161–175` | The extra-member test derives its expected result from the same implementation without comparing against entries stripped of extras. An optimizer that incorrectly increases effective weights according to the number of extra fields passes. |

### Findings introduced by this branch

| Affected test | Finding |
|---|---|
| `test_messages.py:73–84,112–120` | The full-alphabet cases exercise only limit 6, and no encoder test uses zero-weight entries. An encoder that silently caps every length limit at 6, or discards zero-weight entries, passes. A 40-symbol all-zero alphabet at limit 40 would expose both errors. |
| `test_messages.py:8–18,46–71` | The input-preservation assertions use entries already sorted by symbol. An encoder that sorts `entries` in place passes the entire suite. The unsorted Unicode case does not check preservation. |
| `test_messages.py:20–23,86–107` | The completely empty case checks value equality without checking freshness. Returning the input `entries` list as the output `messages` list when both inputs are empty passes, violating the no-alias requirement. |

These gaps do not invalidate the functional verdict. The branch adds effective regressions, and its implementation correctly handles the uncovered cases.

## Verification

- All **20 collected tests passed** on the branch.
- All **8 new tests failed** against the base implementation.
- Existing tests and the Makefile are unchanged.
- The working tree remains clean.