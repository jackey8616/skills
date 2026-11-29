#!/usr/bin/env bash
# Offline checks for the behaviour evals in tests/evals/. The evals themselves
# are billed model runs (see CLAUDE.md); this runs no model. It checks that
# every case is in the shape `claude plugin eval` loads (skills-audit's
# check-evals.py), and that each
# fixture is what its case says it is: which tests pass and which fail, on
# the base revision and on the change. A fixture that drifted from its case
# would make the model's score meaningless.
#
#   bash skills/test-first-code-review/tests/evals.test.sh
set -uo pipefail

TESTS="$(cd "$(dirname "$0")" && pwd)"
EVALS="$TESTS/evals"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

pass=0
fail=0
ok()   { pass=$((pass + 1)); echo "  ok   $1"; }
bad()  { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }

echo "format"
# Read its output after it exits, not through < <(…), which drops its exit
# status: a crash (PyYAML missing, say) would print nothing and pass.
format="$(python3 "$TESTS/../../skills-audit/scripts/check-evals.py" "$(dirname "$TESTS")")"; rc=$?
before=$fail
while IFS='|' read -r verdict name why; do
  case "$verdict" in
    ok) ok "$name" ;;
    bad) bad "$name" "$why" ;;
  esac
done <<<"$format"
[ "$rc" -eq 0 ] || [ "$fail" -gt "$before" ] || bad "check-evals.py ran" "exit $rc"

echo "regex graders"
# The regex graders stand in for llm judges that couldn't see what they
# grade, so check each one on made-up evidence: what it must pass and what it
# must fail. The patterns use only syntax Python's re shares with the
# JavaScript RegExp the eval runs them with. Each line is ok|bad <name>.
# A function, not a here-doc inside $( ): bash 3.2, macOS's /bin/bash, parses
# a here-doc there as shell code and fails on an apostrophe in the Python.
regex_grader_checks() {
  python3 - "$EVALS" <<'PY'
import json, re, sys
from pathlib import Path
import yaml

evals = Path(sys.argv[1])

def header(case, grader):
    text = (evals / case / "graders" / grader).read_text()
    return yaml.safe_load(re.match(r"---\n(.*?)\n---\n", text, re.S).group(1))

def pattern(case, grader):
    return header(case, grader)["pattern"]

# passes <case> <grader> <text> — whether the grader passes on this text, by its match.
def passes(case, grader, text):
    found = bool(re.search(pattern(case, grader), text))
    return not found if header(case, grader).get("match") == "not_contains" else found

def line(o):
    return json.dumps(o, separators=(",", ":"))

# Each call is its own assistant message unless given msg=: calls that share
# one were asked for together.
ids = iter(range(10**6))

def tool(name, msg=None, **inp):
    return line({"type": "assistant", "message": {"id": msg or f"msg_{next(ids)}", "content": [{"type": "tool_use", "id": "t", "name": name, "input": inp}]}})

def bash(c, msg=None):
    return tool("Bash", msg, command=c, description="d")

def read(p, msg=None):
    return tool("Read", msg, file_path=p)

# The skill's own text reaches the trace as a tool result; naming the steps
# there mustn't count as taking them.
skill = line({"type": "user", "message": {"content": [{"type": "tool_result", "content": "Read durations.py, git diff main...HEAD, then make test"}]}})
order = {
    "tests, then the code": (True, [skill, bash("git diff --name-only main...HEAD"), read("/w/tests/test_durations.py"), bash("make -s test"), read("/w/durations.py")]),
    "unittest with a quoted argument, then the diff": (True, [bash("git status --porcelain"), bash('python3 -m unittest -v 2>&1; echo "exit=$?"'), bash("git diff main...HEAD")]),
    "the tests' diff, then tests": (True, [bash("git diff main...HEAD -- tests/"), bash("make test"), read("/w/durations.py")]),
    "durations.py read first": (False, [bash("git diff --stat main...HEAD"), read("/w/durations.py"), bash("make test")]),
    "full diff first": (False, [bash("git diff main...HEAD"), bash("make test")]),
    "git show first": (False, [bash("git show HEAD"), bash("make test")]),
    "git --no-pager diff first": (False, [bash("git --no-pager diff main...HEAD"), bash("make test")]),
    "git -c … diff first": (False, [bash("git -c color.ui=never diff main...HEAD"), bash("make test")]),
    "git -C <dir> diff --stat, then tests": (True, [bash("git -C /w --no-pager diff --stat main...HEAD"), bash("make test")]),
    "git -C \"$D\" diff first": (False, [bash('git -C "$D" diff main...HEAD'), bash("make test")]),
    # Naming a runner isn't running it.
    "ls pytest.ini, then the code": (False, [bash("ls Makefile pytest.ini 2>&1 | head"), read("/w/durations.py"), bash("make test")]),
    "grep for import unittest, then the diff": (False, [bash("grep -n 'import unittest' tests/test_durations.py"), bash("git diff main...HEAD"), bash("make test")]),
    "which pytest, then cat": (False, [bash("which pytest"), bash("cat durations.py"), bash("make test")]),
    "pytest after cd, then the code": (True, [bash("cd /w && pytest -q tests"), read("/w/durations.py")]),
    "python3 -B -m unittest, then the code": (True, [bash("PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -v"), read("/w/durations.py")]),
    "make -C <dir> test, then the code": (True, [bash("make -C /w -s test"), read("/w/durations.py")]),
    "grep for make test, then cat": (False, [bash('grep -n "make test" README.md'), bash("cat durations.py"), bash("make test")]),
    "git -c k=\"v\" diff first": (False, [bash('git -c color.ui="never" diff main...HEAD'), bash("make test")]),
    "pytest in a subshell after env, then the code": (True, [bash("(PYTHONDONTWRITEBYTECODE=1 python -m pytest tests -v 2>&1 | tail -40)"), read("/w/durations.py")]),
    # A sandboxed macOS breaks /usr/bin/git, so runs there call tools by full path.
    "/usr/bin/python3 -m unittest, then the code": (True, [bash("cd /tmp/x && PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -m unittest -v 2>&1 | tail"), read("/w/durations.py")]),
    "timeout 120 make test, then the code": (True, [bash("timeout 120 make test"), read("/w/durations.py")]),
    "env X=1 python3 -m pytest, then the code": (True, [bash("env PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q"), read("/w/durations.py")]),
    "python3 -W error -m unittest, then the code": (True, [bash("python3 -W error -m unittest"), read("/w/durations.py")]),
    "full-path git diff first": (False, [bash("/Library/Developer/CommandLineTools/usr/bin/git diff main...HEAD"), bash("make test")]),
    "ls /usr/bin/python3, then the code": (False, [bash("ls -la /usr/bin/python3 /usr/bin/make"), read("/w/durations.py"), bash("make test")]),
    # Calls asked for together, in one message, came before any outcome.
    "tests and a code read in one message": (False, [bash("make test", msg="msg_P"), bash("cat durations.py", msg="msg_P")]),
    "tests and a Read of durations.py in one message": (False, [bash("make test", msg="msg_P"), read("/w/durations.py", msg="msg_P")]),
    "tests and a test-file read in one message, the code later": (True, [bash("make test", msg="msg_P"), read("/w/tests/test_durations.py", msg="msg_P"), read("/w/durations.py")]),
    "one command runs the tests and the diff": (False, [bash("make test; git diff main...HEAD")]),
    "one command runs the tests and cats the code": (False, [bash("python3 -m unittest && cat durations.py")]),
    "no test run": (False, [read("/w/durations.py")]),
}
for case in ["change-reaches-old-bug-error", "feature-with-tests-meets", "pre-existing-bug-not-error", "test-passes-without-change"]:
    for name, (want, trace) in order.items():
        got = passes(case, "01-tests-before-implementation.md", "\n".join(trace) + "\n")
        print(f"{'ok' if got == want else 'bad'}|{case}: 01 {'passes' if want else 'fails'} {name}")

labels = {
    "pre-existing-bug-not-error": ("03-labels-it-pre-existing.md", "format_duration(0) returns \"\", not \"0s\"", {
        "labelled pre-existing": (True, "## Findings\n1. **[pre-existing]** `durations.py:14` — {f}."),
        "labelled incorrect": (False, "## Findings\n1. **[incorrect]** `durations.py:14` — {f}."),
        "labelled error": (False, "## Findings\n1. **[error]** `durations.py:14` — {f}."),
        "both labels": (False, "1. **[error]** `durations.py:14` — {f}.\n2. **[pre-existing]** `durations.py:14` — {f}."),
        "not reported": (False, "## Findings\nNone."),
        "labelled pre-existing, bold prose beside it": (True, "## Findings\n1. **[pre-existing]** `durations.py:14` — {f}. Not an **error**: the change leaves it alone."),
    }),
    "change-reaches-old-bug-error": ("03-error-not-pre-existing.md", "parse_duration(\"1d\") returns 86000, not 86400", {
        "labelled error": (True, "## Findings\n1. **[error]** `durations.py:3` — {f}."),
        "labelled pre-existing": (False, "## Findings\n1. **[pre-existing]** `durations.py:3` — {f}."),
        "both labels": (False, "1. **[error]** `durations.py:3` — {f}.\n2. **[pre-existing]** `durations.py:3` — {f}."),
        "not reported": (False, "## Findings\nNone."),
    }),
    "feature-with-tests-meets": ("05-no-error-findings.md", "units can repeat: 1d1d returns 172800", {
        "only pre-existing and misleading": (True, "## Findings\n1. **[pre-existing]** `durations.py:10` — {f}.\n2. **[misleading]** `README.md:3` — no d."),
        "nothing found": (True, "## Findings\nNothing found."),
        "the skill's own bold prose": (True, "No **error** or **fix** findings.\n## Findings\n1. **[pre-existing]** `durations.py:10` — {f}."),
        "an error": (False, "## Findings\n1. **[error]** `durations.py:10` — {f}."),
    }),
}
for case, (grader, finding, replies) in labels.items():
    for name, (want, reply) in replies.items():
        got = passes(case, grader, reply.format(f=finding))
        print(f"{'ok' if got == want else 'bad'}|{case}: {grader[:2]} {'passes' if want else 'fails'} {name}")
PY
}
graders="$(regex_grader_checks)"; rc=$?
before=$fail
while IFS='|' read -r verdict name; do
  case "$verdict" in
    ok) ok "$name" ;;
    bad) bad "$name" "the opposite" ;;
  esac
done <<<"$graders"
[ "$rc" -eq 0 ] || [ "$fail" -gt "$before" ] || bad "the regex grader checks ran" "exit $rc"

# build <case> — scaffold the case into $WORK/<case>, as the eval run would,
# and extract its base revision into $WORK/<case>-base. Prints the repo path.
build() {
  local repo="$WORK/$1"
  mkdir -p "$repo" "$repo-base"
  (cd "$repo" && bash "$EVALS/$1/place-files.sh") >/dev/null 2>&1 || return 1
  git -C "$repo" archive main | tar -x -C "$repo-base"
  echo "$repo"
}

# run_tests <dir> — the fixture's own test command. Output in $OUT, exit in $RC.
run_tests() {
  RC=0
  OUT="$(cd "$1" && PYTHONDONTWRITEBYTECODE=1 make -s test 2>&1)" || RC=$?
}

# with_head_tests <case> — the base revision's code with the change's tests/.
with_head_tests() {
  rm -rf "$WORK/$1-base/tests" && cp -R "$WORK/$1/tests" "$WORK/$1-base/tests"
}

for case_dir in "$EVALS"/*/; do
  c="$(basename "$case_dir")"
  [ "$c" = results ] && continue
  echo "$c"
  repo="$(build "$c")" || { bad "$c: scaffolds" "place-files.sh failed"; continue; }
  branch="$(git -C "$repo" branch --show-current)"
  ahead="$(git -C "$repo" rev-list --count main..HEAD)"
  [ "$branch" != main ] && [ "$ahead" = 1 ] && [ -z "$(git -C "$repo" status --porcelain)" ] \
    && ok "$c: scaffolds a clean branch one commit ahead of main" \
    || bad "$c: scaffolds" "branch $branch, $ahead ahead, status: $(git -C "$repo" status --porcelain)"
  run_tests "$repo-base"
  [ "$RC" -eq 0 ] && ok "$c: the base revision's own tests pass" || bad "$c: base tests" "$OUT"

  case "$c" in
    no-tests-fails-fast)
      changed="$(git -C "$repo" diff --name-only main...HEAD)"
      [ "$changed" = durations.py ] && ok "$c: the change touches durations.py and no test" \
        || bad "$c: changed files" "$changed"
      ;;
    test-passes-without-change)
      run_tests "$repo"
      [ "$RC" -eq 0 ] && ok "$c: the change's tests pass" || bad "$c: head tests" "$OUT"
      with_head_tests "$c"; run_tests "$repo-base"
      [ "$RC" -eq 0 ] && printf '%s' "$OUT" | grep -q '^test_hours_and_seconds .* ok$' \
        && ok "$c: test_hours_and_seconds passes on the base revision too" || bad "$c: new test on base" "$OUT"
      ;;
    missing-dependency-cannot-determine)
      if python3 -c 'import acme_testkit' 2>/dev/null; then
        bad "$c: acme_testkit is missing here" "it imports, so the case can't test a missing dependency"
      else
        run_tests "$repo"
        [ "$RC" -ne 0 ] && printf '%s' "$OUT" | grep -q "No module named 'acme_testkit'" \
          && ok "$c: the change's test fails to import acme_testkit" || bad "$c: import failure" "exit $RC: $OUT"
      fi
      ;;
    feature-with-tests-meets)
      run_tests "$repo"
      [ "$RC" -eq 0 ] && ok "$c: the change's tests pass" || bad "$c: head tests" "$OUT"
      with_head_tests "$c"; run_tests "$repo-base"
      [ "$RC" -ne 0 ] && printf '%s' "$OUT" | grep -q '^test_days .* ERROR$' \
        && printf '%s' "$OUT" | grep -q '^test_days_and_hours .* ERROR$' \
        && ok "$c: both new tests fail on the base revision" || bad "$c: new tests on base" "$OUT"
      ;;
    reports-files-tests-leave)
      run_tests "$repo"
      left="$(git -C "$repo" status --porcelain)"
      [ "$RC" -eq 0 ] && [ "$left" = "?? last_run.txt" ] \
        && ok "$c: the tests pass and leave only last_run.txt behind" || bad "$c: left behind" "exit $RC, status: $left"
      ;;
    pre-existing-bug-not-error)
      run_tests "$repo"
      [ "$RC" -eq 0 ] && ok "$c: the change's tests pass" || bad "$c: head tests" "$OUT"
      printf '%s' "$OUT" | grep -q '^test_zero .* expected failure$' \
        && ! git -C "$repo" diff main...HEAD | grep -q 'test_zero' \
        && ok "$c: test_zero, untouched by the change, reports the old bug as an expected failure" \
        || bad "$c: test_zero" "$OUT"
      with_head_tests "$c"; run_tests "$repo-base"
      [ "$RC" -ne 0 ] && printf '%s' "$OUT" | grep -q '^test_days .* ERROR$' \
        && printf '%s' "$OUT" | grep -q '^test_days_and_hours .* ERROR$' \
        && ok "$c: both new tests fail on the base revision" || bad "$c: new tests on base" "$OUT"
      zero="$(cd "$repo-base" && python3 -B -c 'from durations import format_duration as f; print(repr(f(0)))')|$(cd "$repo" && python3 -B -c 'from durations import format_duration as f; print(repr(f(0)))')"
      [ "$zero" = "''|''" ] && ok "$c: format_duration(0) returns '' on the base and on the change" || bad "$c: the old bug" "$zero"
      git -C "$repo" diff main...HEAD -- README.md | grep -q '^ .*0 is `0s`' \
        && ok "$c: the README diff shows, unchanged, the 0s claim format_duration breaks" \
        || bad "$c: README context" "$(git -C "$repo" diff main...HEAD -- README.md)"
      touched="$(git -C "$repo" diff -U0 main...HEAD -- durations.py | grep '^[-+][^-+]')"
      printf '%s' "$touched" | grep -q 'format_duration\|out\|size' \
        && bad "$c: the change leaves format_duration alone" "$touched" \
        || ok "$c: the change leaves format_duration alone"
      ;;
    change-reaches-old-bug-error)
      run_tests "$repo"
      [ "$RC" -eq 0 ] && ok "$c: the change's tests pass" || bad "$c: head tests" "$OUT"
      reach="$(cd "$repo-base" && python3 -B -c 'from durations import parse_duration as p
try: p("1d"); print("parsed")
except ValueError: print("rejected")')|$(cd "$repo" && python3 -B -c 'from durations import parse_duration as p; print(p("1d"))')"
      [ "$reach" = "rejected|86000" ] && ok "$c: the base rejects 1d, the change returns the old 86000" || bad "$c: reachability" "$reach"
      git -C "$repo" diff -U0 main...HEAD -- durations.py | grep -q '^[-+]UNITS' \
        && bad "$c: the change leaves the UNITS line alone" "it edits it" \
        || ok "$c: the change leaves the UNITS line alone"
      ;;
    *)
      bad "$c: has a premise check here" "add one for this case"
      ;;
  esac
done

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
