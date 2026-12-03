#!/usr/bin/env bash
# Offline test: prune-suggestion's own copy of the test-path rule, in
# scripts/evidence.py, gives the same answer as review-loop's gate rule,
# is_test in skills/review-loop/scripts/review_loop.py, imported from this
# repo, for a path in each of TEST_DIRS, each of TEST_NAMES, and paths that
# are not tests. Also that both copies list the same patterns, and that
# `evidence.py is-test` prints the rule's answer.
#
#   bash skills/prune-suggestion/tests/is-test.test.sh
set -uo pipefail

SKILL="$(cd "$(dirname "$0")/.." && pwd)"
REVIEW="$(cd "$SKILL/../review-loop/scripts" && pwd)"
export PYTHONDONTWRITEBYTECODE=1

out="$(python3 - "$SKILL/scripts" "$REVIEW" <<'PY'
import importlib.util
import sys


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mine = load("evidence", sys.argv[1] + "/evidence.py")
theirs = load("review_loop", sys.argv[2] + "/review_loop.py")

paths = [
    # TEST_DIRS, at the top and deeper
    "test/helpers.py", "tests/run.sh", "a/__tests__/x.js", "spec/models/user.rb", "pkg/tests/deep/x.go",
    # TEST_NAMES
    "test_calc.py", "src/calc_test.py", "pkg/thing_test.go", "web/app.test.ts", "web/app.spec.js",
    "lib/user_spec.rb", "src/main/FooTest.java", "Proj/FooTests.cs", "conftest.py", "a/b/conftest.py",
    # not tests
    "src/calc.py", "README.md", "testing/x.py", "src/latest.py", "contest.py", "tests", "spec.md",
    "src/test.py", "Test/x.py", "src/protest_x.py", "src/mytests/x.py", "lib/testsuite.rb",
]
bad = 0
for p in paths:
    a, b = mine.is_test(p), theirs.is_test(p)
    print(("ok   " if a == b else "FAIL ") + "%s: %s, review-loop %s" % (p, a, b))
    bad += a != b
for d in theirs.TEST_DIRS:
    covered = any(p.split("/")[:-1].count(d) for p in paths)
    print(("ok   " if covered else "FAIL ") + "a path under %s/ is in the list" % d)
    bad += not covered
import fnmatch
for pat in theirs.TEST_NAMES:
    covered = any(fnmatch.fnmatchcase(p.split("/")[-1], pat) for p in paths)
    print(("ok   " if covered else "FAIL ") + "a path matching %s is in the list" % pat)
    bad += not covered
same = (mine.TEST_DIRS, mine.TEST_NAMES) == (theirs.TEST_DIRS, theirs.TEST_NAMES)
print(("ok   " if same else "FAIL ") + "both copies list the same TEST_DIRS and TEST_NAMES")
bad += not same
print("BAD=%d" % bad)
PY
)"
printf '%s\n' "$out" | sed '/^BAD=/d; s/^/  /'
bad="$(printf '%s\n' "$out" | sed -n 's/^BAD=//p')"
[ -n "$bad" ] || bad=1

cli="$(python3 "$SKILL/scripts/evidence.py" is-test tests/x.py src/x.py pkg/a_test.go)"
if [ "$cli" = "$(printf 'test tests/x.py\nnot-test src/x.py\ntest pkg/a_test.go')" ]; then
  echo "  ok   evidence.py is-test prints the rule's answer per path"
else
  echo "  FAIL evidence.py is-test — got: $cli"; bad=$((bad + 1))
fi

echo
[ "$bad" -eq 0 ] && echo "all passed" || echo "$bad failed"
[ "$bad" -eq 0 ]
