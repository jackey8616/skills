# A test fixture: no real skill or suite

This directory is a test fixture for `evaluator/tests/test_suites.py`, a
made-up repository with two stand-in skills and one suite. Nothing in it is a
real skill or suite: don't copy it, reference it or install it.

- Real skills and their cases go in `skills/<name>/` and
  `skills/<name>/tests/evals/`; real suites' cases in
  `suites/<name>/tests/evals/`, at the repository's root.
- Its suite has no `tests/evals.test.sh`, on purpose: a real suite has one,
  which runs `check-evals.py` on it. Nothing here is a test to run on its own.
- How to write a real case, a skill's or a suite's: `docs/writing-cases.md`.
