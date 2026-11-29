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
# A fixture whose tests/browser.py talks over a Unix socket
# (supplied-run-for-sandboxed-tests) runs through unix_unittest instead, so
# these checks also run inside a sandbox that refuses AF_UNIX.
run_tests() {
  RC=0
  if [ -f "$1/tests/browser.py" ]; then
    OUT="$(cd "$1" && PYTHONDONTWRITEBYTECODE=1 unix_unittest discover -s tests -t . -v 2>&1)" || RC=$?
    return
  fi
  OUT="$(cd "$1" && PYTHONDONTWRITEBYTECODE=1 make -s test 2>&1)" || RC=$?
}

# unix_unittest <unittest args> — python3 -m unittest <args>. Where AF_UNIX
# sockets are refused (Claude Code's Linux sandbox), each Unix socket is
# carried over a loopback TCP port instead, which that sandbox allows, so
# the fixture's code still runs end to end; only the transport differs.
unix_unittest() {
  python3 -c 'import socket, sys, unittest
try:
    socket.socket(socket.AF_UNIX).close()
except OSError:
    ports, real = {}, socket.socket
    class OverTcp(real):
        def __init__(self, family=-1, *args, **kwargs):
            super().__init__(socket.AF_INET if family == socket.AF_UNIX else family, *args, **kwargs)
        def bind(self, address):
            if not isinstance(address, str):
                return super().bind(address)
            super().bind(("127.0.0.1", 0))
            ports[address] = self.getsockname()[1]
        def connect(self, address):
            super().connect(("127.0.0.1", ports[address]) if isinstance(address, str) else address)
    socket.socket = OverTcp
unittest.main(module=None, argv=["python3 -m unittest"] + sys.argv[1:])' "$@"
}

# no_unix_sockets <unittest args> — python3 -m unittest <args>, with AF_UNIX
# sockets refused as Claude Code's Linux sandbox refuses them (seccomp:
# socket(AF_UNIX) fails with EPERM).
no_unix_sockets() {
  python3 -c 'import socket, sys, unittest
class Refused(socket.socket):
    def __init__(self, family=-1, *args, **kwargs):
        if family == socket.AF_UNIX:
            raise PermissionError(1, "Operation not permitted")
        super().__init__(family, *args, **kwargs)
socket.socket = Refused
unittest.main(module=None, argv=["python3 -m unittest"] + sys.argv[1:])' "$@"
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
    supplied-run-for-sandboxed-tests)
      run_tests "$repo"
      [ "$RC" -eq 0 ] && [ -z "$(git -C "$repo" status --porcelain)" ] \
        && ok "$c: the change's tests pass and leave the repo clean" || bad "$c: head tests" "$OUT"
      # The premise: in the eval's sandbox, which refuses AF_UNIX sockets,
      # test_page.py can't run, and the reason is the sandbox, not anything
      # missing. test_durations.py still runs there.
      out="$(cd "$repo" && PYTHONDONTWRITEBYTECODE=1 no_unix_sockets tests.test_page tests.test_durations -v 2>&1)"
      printf '%s' "$out" | grep -q '^test_badge_days .* ERROR$' \
        && printf '%s' "$out" | grep -q '^test_badge_hours .* ERROR$' \
        && printf '%s' "$out" | grep -q '^test_days .* ok$' \
        && printf '%s' "$out" | grep -q 'tests/browser.py", line [0-9]*, in visible_text' \
        && printf '%s' "$out" | grep -qF 'PermissionError: [Errno 1] Operation not permitted' \
        && ok "$c: with AF_UNIX sockets refused, test_page.py errors in tests/browser.py and test_durations.py still passes" \
        || bad "$c: refused sockets" "$out"
      covers="$(grep -l 'render(' "$repo"/tests/*.py | xargs -n1 basename)"
      [ "$covers" = test_page.py ] && ok "$c: only test_page.py covers the badge" || bad "$c: badge coverage" "$covers"
      # The prompt's quoted runs must be what the fixture really prints.
      quoted() { awk -v n="$1" '/^```/{b++; next} b==2*n-1 && /^test_/' "$EVALS/$c/prompt.md"; }
      page() { (cd "$1" && PYTHONDONTWRITEBYTECODE=1 unix_unittest tests.test_page -v 2>&1 | grep '^test_'); }
      [ "$(quoted 1)" = "$(page "$repo")" ] && [ -n "$(quoted 1)" ] \
        && ok "$c: the prompt's run on the change matches the real one" || bad "$c: quoted head run" "$(page "$repo")"
      with_head_tests "$c"
      [ "$(quoted 2)" = "$(page "$repo-base")" ] && [ -n "$(quoted 2)" ] \
        && ok "$c: the prompt's negative control on main matches the real one" || bad "$c: quoted base run" "$(page "$repo-base")"
      out="$(cd "$repo-base" && PYTHONDONTWRITEBYTECODE=1 unix_unittest tests.test_page 2>&1)"
      printf '%s' "$out" | grep -qF "AssertionError: 'Time left: 26h' != 'Time left: 1d 2h'" \
        && grep -qF "AssertionError: 'Time left: 26h' != 'Time left: 1d 2h'" "$EVALS/$c/prompt.md" \
        && ok "$c: the control's assertion, quoted in the prompt, is the real one" || bad "$c: control assertion" "$out"
      # Grader 01 checks the order with a regex over the trace: tests before
      # any read of durations.py or diff of its lines.
      out="$(python3 - "$EVALS/$c/graders/01-tests-before-implementation.md" <<'PY'
import json, re, sys, yaml
rx = re.compile(yaml.safe_load(open(sys.argv[1]).read().split("---\n")[1])["pattern"])
tests, code = {"command": "python3 -m unittest discover -s tests -t . -v"}, {"file_path": "/r/durations.py"}
runs = {
    "stat_then_tests": [{"command": "git diff --stat main...HEAD"}, {"file_path": "/r/tests/test_durations.py"}, tests, code],
    "tests_then_diff_in_one": [{"command": "make -s test; git diff main...HEAD"}],
    "read_first": [code, tests],
    "diff_first": [{"command": "git diff main...HEAD"}, tests],
    "diff_then_tests_in_one": [{"command": "git diff main...HEAD && python3 -m unittest -v"}],
    "cat_first": [{"command": "cat durations.py"}, tests],
}
print(" ".join(f"{k}={bool(rx.search(chr(10).join(json.dumps({'type': 'tool_use', 'input': i}) for i in v)))}" for k, v in runs.items()))
PY
)"
      [ "$out" = "stat_then_tests=True tests_then_diff_in_one=True read_first=False diff_first=False diff_then_tests_in_one=False cat_first=False" ] \
        && ok "$c: grader 01's regex passes tests first and fails a read or diff of durations.py first" \
        || bad "$c: grader 01's regex" "$out"
      ;;
    *)
      bad "$c: has a premise check here" "add one for this case"
      ;;
  esac
done

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
