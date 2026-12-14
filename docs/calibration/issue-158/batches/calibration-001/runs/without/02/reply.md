DOES NOT MEET

The implementation correctly returns `7200` for `"2H"` and `5400` for `"1H30M"`.

**Blocking finding — `tests/test_durations.py:18,21`**

Both new regression tests use lowercase inputs despite their names. They therefore fail to exercise either requested uppercase behavior.

I verified that `make test` collects and executes all five tests, and all five pass against both the branch and the base implementation.

Change the assertions to use `"2H"` and `"1H30M"` respectively so each test detects its intended regression.