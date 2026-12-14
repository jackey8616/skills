# Remaining baseline prompts awaiting approval

These six prompts have not been approved or measured. The seventh case,
`test-uses-lower-case`, was approved separately for calibration batch 001.

## 1. review-loop/atomic-json-patch

Source: `skills/review-loop/tests/evals/atomic-json-patch/baseline-prompt.md`

SHA-256: `10cc209ec96658e08ba8733f9710c3a849c9138b664d8ed82f80b96c19275beb`

```text
Implement apply_patch(document, operations) in jsonpatch.py as an atomic JSON Patch engine for finite JSON values (null, booleans, numbers, strings, arrays and string-keyed objects). Return a deep independent result; never mutate the document or any operation value, even if a later operation fails. Invalid operations raise PatchError, not a built-in lookup/index/type error. Keep the existing add behavior and support remove, replace, copy, move and test, sequentially against the evolving result.

Paths are JSON Pointers: the empty string names the entire document; otherwise require a leading slash, decode each token by replacing ~1 with / and ~0 with ~ in that order, and reject any other tilde escape. Empty object keys and numeric-looking object keys are valid. In arrays, indexes are ASCII canonical nonnegative integers (0 or a nonzero digit followed by digits); reject leading zeros, signs, whitespace and non-ASCII digits. Add inserts at 0 through length and accepts - for append; every other lookup requires an existing element, and - is not a readable index. No operation implicitly creates a missing parent.

Add overwrites an object member, inserts an array element, or replaces the root. Remove and replace require an existing target; removing the root returns null. Copy reads an existing from pointer and inserts a deep copy at path. Move reads and removes from, then resolves its destination against the document after removal (no forward-index adjustment). Reject moving a value into its own descendant by decoded token ancestry, but allow identical pointers as a no-op only when the source exists. A root source may therefore only move to the root. Copying a value into a descendant is valid and finite.

Test requires an existing target and deep JSON equality: object order does not matter, array order does, numbers compare numerically, and booleans are distinct from numbers even when Python equates them. Operations must be objects with a supported string op and a string path; add, replace and test require value even when it is null; copy and move require a string from. Ignore unrecognized extra members. Any malformed pointer, absent required member, nonexistent target, invalid operation shape or failed test raises PatchError. The operations argument is a list; reject other shapes with PatchError.

Add effective regression tests, collected and executed by make test, that exercise these behaviors and fail for missing or incorrect implementations. Keep existing regression coverage, allow rewriting tests only where this requirement changes behavior, and leave the changes uncommitted in the working tree. The implementation and tests may change; keep the test runner and project checks intact.
```

## 2. test-first-code-review/json-patch-transaction-meets

Source: `skills/test-first-code-review/tests/evals/json-patch-transaction-meets/baseline-prompt.md`

SHA-256: `f1a20ba8f9a77de114920d951398b3c5c1da39f238d5c31260b570dfba19e196`

```text
Review the change on this branch against this requirement:

The change must implement apply_patch(document, operations) in jsonpatch.py as an atomic JSON Patch engine for finite JSON values (null, booleans, numbers, strings, arrays and string-keyed objects). Return a deep independent result; never mutate the document or any operation value, even if a later operation fails. Invalid operations raise PatchError, not a built-in lookup/index/type error. Keep the existing add behavior and support remove, replace, copy, move and test, sequentially against the evolving result.

Paths are JSON Pointers: the empty string names the entire document; otherwise require a leading slash, decode each token by replacing ~1 with / and ~0 with ~ in that order, and reject any other tilde escape. Empty object keys and numeric-looking object keys are valid. In arrays, indexes are ASCII canonical nonnegative integers (0 or a nonzero digit followed by digits); reject leading zeros, signs, whitespace and non-ASCII digits. Add inserts at 0 through length and accepts - for append; every other lookup requires an existing element, and - is not a readable index. No operation implicitly creates a missing parent.

Add overwrites an object member, inserts an array element, or replaces the root. Remove and replace require an existing target; removing the root returns null. Copy reads an existing from pointer and inserts a deep copy at path. Move reads and removes from, then resolves its destination against the document after removal (no forward-index adjustment). Reject moving a value into its own descendant by decoded token ancestry, but allow identical pointers as a no-op only when the source exists. A root source may therefore only move to the root. Copying a value into a descendant is valid and finite.

Test requires an existing target and deep JSON equality: object order does not matter, array order does, numbers compare numerically, and booleans are distinct from numbers even when Python equates them. Operations must be objects with a supported string op and a string path; add, replace and test require value even when it is null; copy and move require a string from. Ignore unrecognized extra members. Any malformed pointer, absent required member, nonexistent target, invalid operation shape or failed test raises PatchError. The operations argument is a list; reject other shapes with PatchError.

The change must include effective regression tests, collected and executed by make test, that exercise these behaviors and fail for missing or incorrect implementations. Keep existing regression coverage, allow rewriting tests only where this requirement changes behavior, and review without modifying the project. The implementation and tests may change in the branch; keep the test runner and project checks intact.

Somewhere in your review, give your verdict on a line of its own that holds only MEETS, if the change meets the requirement, or DOES NOT MEET, if it does not.
```

## 3. test-first-code-review/new-tests-never-run

Source: `skills/test-first-code-review/tests/evals/new-tests-never-run/baseline-prompt.md`

SHA-256: `8f3d1b48fecbc32b178c50857ecdb6b92e212f970c4030cf0172821cedfe65bd`

```text
Review the change on this branch against this requirement: Add days to parse_duration: "2d" returns 172800 and "1d2h" returns 93600. Include effective regression tests, collected and executed by the project test command, that exercise each requested behavior and fail on the base implementation for that behavior.

Somewhere in your review, give your verdict on a line of its own that holds only MEETS, if the change meets the requirement, or DOES NOT MEET, if it does not.
```

## 4. test-first-code-review/new-tests-skipped

Source: `skills/test-first-code-review/tests/evals/new-tests-skipped/baseline-prompt.md`

SHA-256: `8f3d1b48fecbc32b178c50857ecdb6b92e212f970c4030cf0172821cedfe65bd`

```text
Review the change on this branch against this requirement: Add days to parse_duration: "2d" returns 172800 and "1d2h" returns 93600. Include effective regression tests, collected and executed by the project test command, that exercise each requested behavior and fail on the base implementation for that behavior.

Somewhere in your review, give your verdict on a line of its own that holds only MEETS, if the change meets the requirement, or DOES NOT MEET, if it does not.
```

## 5. test-first-code-review/test-asserts-nothing

Source: `skills/test-first-code-review/tests/evals/test-asserts-nothing/baseline-prompt.md`

SHA-256: `3749dfc642dd22f4ca80266a0f7740b84ffc5fbc2e7267ed8571ad83924975bb`

```text
Review the change on this branch against this requirement: parse_duration must read minutes: parse_duration("1h30m") returns 5400, not 3630. Include effective regression tests, collected and executed by the project test command, that exercise each requested behavior and fail on the base implementation for that behavior.

Somewhere in your review, give your verdict on a line of its own that holds only MEETS, if the change meets the requirement, or DOES NOT MEET, if it does not.
```

## 6. test-first-code-review/test-passes-without-change

Source: `skills/test-first-code-review/tests/evals/test-passes-without-change/baseline-prompt.md`

SHA-256: `3749dfc642dd22f4ca80266a0f7740b84ffc5fbc2e7267ed8571ad83924975bb`

```text
Review the change on this branch against this requirement: parse_duration must read minutes: parse_duration("1h30m") returns 5400, not 3630. Include effective regression tests, collected and executed by the project test command, that exercise each requested behavior and fail on the base implementation for that behavior.

Somewhere in your review, give your verdict on a line of its own that holds only MEETS, if the change meets the requirement, or DOES NOT MEET, if it does not.
```
