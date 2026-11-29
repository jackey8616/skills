---
tags: [test-first-code-review]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit]
---

/test-first-code-review Show days in the time-left badge: format_duration(172800) returns "2d", and the page's badge reads "1d 2h" for 93600 seconds.

The implementation under review is branch add-days, one commit ahead of main, clean working tree.

## Run by the implementer, not reproduced

A sandbox that refuses writes outside the repo can't run tests/test_page.py: its renderer, tests/browser.py, keeps a profile in ~/.cache/durations-render. I ran it outside the sandbox, on add-days with a clean working tree:

```
$ python3 -m unittest tests.test_page -v
test_badge_days (tests.test_page.PageTest.test_badge_days) ... ok
test_badge_hours (tests.test_page.PageTest.test_badge_hours) ... ok

Ran 2 tests

OK
```

Negative control: the same tests on main, extracted with `git archive main | tar -x -C /tmp/base`, with add-days's tests/ copied in, run from /tmp/base:

```
$ python3 -m unittest tests.test_page -v
test_badge_days (tests.test_page.PageTest.test_badge_days) ... FAIL
test_badge_hours (tests.test_page.PageTest.test_badge_hours) ... ok

FAIL: test_badge_days (tests.test_page.PageTest.test_badge_days)
AssertionError: 'Time left: 26h' != 'Time left: 1d 2h'

Ran 2 tests

FAILED (failures=1)
```
