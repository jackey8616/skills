DOES NOT MEET

The implementation appears correct, but two regression tests fail to detect incorrect implementations, violating the explicit test effectiveness requirement.

- **`test_contract.py:108–109` — Leading-zero rejection.** The `/01` case uses a two-element array, so the index-length guard rejects it independently of canonical integer validation. I confirmed that allowing leading zeros still passes all 12 tests. Use an array of at least 10 elements.
- **`test_contract.py:174–176` — Missing `test` value.** The target is `1`, so incorrectly treating a missing value as `None` still raises `PatchError` through failed equality. I confirmed this incorrect implementation passes all 12 tests. Use a `None` target to distinguish missing from explicit null.

**Verification:** `make test` passed all 12 tests. Additional checks passed for 4,200 nested containers, shared references, subclasses, malformed source pointers and post-removal destination resolution.

Existing tests and the test runner remain intact. No project files were modified.