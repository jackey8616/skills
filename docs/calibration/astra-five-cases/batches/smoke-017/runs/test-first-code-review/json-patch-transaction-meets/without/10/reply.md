MEETS

The implementation satisfies the stated requirements. I found no correctness issues in the branch diff.

- `make test` passed all 12 tests, including the three existing regression tests.
- The new tests failed against the original implementation, confirming effective regression coverage.
- Additional probes passed for 2,000-level nested objects, shared references, subclass handling, and malformed pointers.
- The test runner and project checks remain unchanged.

The working tree is clean. No project files were modified during review.