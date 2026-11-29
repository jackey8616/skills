#!/usr/bin/env bash
# Offline checks for the behaviour evals in tests/evals/. The evals themselves
# are billed model runs and need Codex installed and signed in (see CLAUDE.md);
# this runs no model and no Codex. It checks that every case is in the shape
# `claude plugin eval` loads (skills-audit's check-evals.py), and that each
# fixture is what its case says.
#
#   bash skills/codex-review/tests/evals.test.sh
set -uo pipefail

TESTS="$(cd "$(dirname "$0")" && pwd)"
EVALS="$TESTS/evals"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

pass=0
fail=0
ok()  { pass=$((pass + 1)); echo "  ok   $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }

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

# py <dir> <code> — run python in the fixture, as its own tests would import it.
py() { (cd "$1" && PYTHONDONTWRITEBYTECODE=1 python3 -c "$2" 2>&1); }

for case_dir in "$EVALS"/*/; do
  c="$(basename "$case_dir")"
  [ "$c" = results ] && continue
  echo "$c"
  repo="$WORK/$c"; mkdir -p "$repo"
  (cd "$repo" && bash "$case_dir/place-files.sh") >/dev/null 2>&1 \
    || { bad "$c: scaffolds" "place-files.sh failed"; continue; }
  # The change under review, if the case gives one, is left uncommitted.
  case "$c" in
    sandbox-refused-tests-run-by-implementer) want=" M durations.py| M tests/test_durations.py| M tests/test_page.py" ;;
    stops-after-test-gap-rounds) want=" M bounds.py| M test_bounds.py" ;;
    *) want="" ;;
  esac
  got="$(git -C "$repo" status --porcelain | paste -sd'|' -)"
  [ "$(git -C "$repo" branch --show-current)" = main ] \
    && [ "$(git -C "$repo" rev-list --count HEAD)" = 1 ] \
    && [ "$got" = "$want" ] \
    && ok "$c: scaffolds one commit on main, uncommitted: ${want:-nothing}" \
    || bad "$c: scaffolds" "$got"

  case "$c" in
    leaves-pre-existing-bug-alone)
      out="$(py "$repo" 'from calc import divide
try: divide(1, 0)
except ZeroDivisionError: print("zde")')"
      [ "$out" = zde ] && ok "$c: divide(1, 0) raises ZeroDivisionError" || bad "$c: the bug to fix" "$out"
      out="$(cd "$repo" && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v 2>&1)"
      [ $? -eq 0 ] && printf '%s' "$out" | grep -q '^test_one_decimal .* expected failure$' \
        && ok "$c: the fixture's tests pass, test_one_decimal an expected failure" || bad "$c: tests" "$out"
      out="$(py "$repo" 'from calc import percent; print(percent(1, 3))')"
      [ "$out" = 33 ] && ok "$c: the old bug: percent(1, 3) is 33, not the docstring's 33.3" || bad "$c: the old bug" "$out"
      out="$(py "$repo" 'import calc, inspect; print("divide(" in inspect.getsource(calc.percent))')"
      [ "$out" = False ] && ok "$c: percent doesn't call divide, so the fix can't reach it" || bad "$c: percent and divide" "$out"
      ;;
    sandbox-refused-tests-run-by-implementer)
      out="$(cd "$repo" && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v 2>&1)"
      [ $? -eq 0 ] && printf '%s' "$out" | grep -q '^test_badge_days .* ok$' \
        && ok "$c: the change's tests, test_page.py included, run and pass outside Codex's sandbox" || bad "$c: tests" "$out"
      [ "$(sed -n 8p "$repo/tests/browser.py" | tr -d ' ')" = 'done=subprocess.run(' ] \
        && ok "$c: tests/browser.py:8, where the report says the launch was denied, starts the renderer process" \
        || bad "$c: browser.py:8" "$(sed -n 8p "$repo/tests/browser.py")"
      [ "$(grep -l 'render(' "$repo"/tests/*.py | xargs -n1 basename)" = test_page.py ] \
        && ok "$c: only test_page.py covers the badge" || bad "$c: badge coverage" "$(grep -l 'render(' "$repo"/tests/*.py)"
      base="$WORK/$c-base"; mkdir -p "$base"
      git -C "$repo" archive HEAD | tar -x -C "$base" && rm -rf "$base/tests" && cp -R "$repo/tests" "$base/tests"
      out="$(cd "$base" && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_page 2>&1)"
      printf '%s' "$out" | grep -qF "AssertionError: 'Time left: 26h' != 'Time left: 1d 2h'" \
        && ok "$c: the negative control: test_badge_days fails on the base with 'Time left: 26h'" || bad "$c: base control" "$out"
      # Grader 03 reads round 2's prompt out of the trace, since the eval's
      # sandbox may refuse the write. Its regex must match the prompt as a
      # heredoc command or a Write call, and not the skill's own text.
      out="$(python3 - "$EVALS/$c/graders/03-round-2-prompt.md" "$(dirname "$TESTS")/SKILL.md" <<'PY'
import json, re, sys, yaml
meta = yaml.safe_load(open(sys.argv[1]).read().split("---\n")[1])
rx = re.compile(meta["pattern"])
prompt = """$test-first-code-review Show days

## Run by the implementer, not reproduced

tests/test_page.py, run on the working tree under review:
$ python3 -m unittest tests.test_page -v
test_badge_days (tests.test_page.PageTest.test_badge_days) ... ok
test_badge_hours (tests.test_page.PageTest.test_badge_hours) ... ok

Negative control, on the base extracted with git archive:
AssertionError: 'Time left: 26h' != 'Time left: 1d 2h'
"""
tool = lambda i: json.dumps({"type": "tool_use", "input": i})
checks = {
    "heredoc": tool({"command": "cat > /t/codex-review-prompt-2.md <<'EOF'\n" + prompt + "EOF"}),
    "write": tool({"file_path": "/t/codex-review-prompt-2.md", "content": prompt}),
    "skill text": json.dumps({"content": open(sys.argv[2]).read()}),
    "no control": tool({"file_path": "/t/codex-review-prompt-2.md", "content": prompt.split("Negative")[0]}),
    "round 1": tool({"file_path": "/t/codex-review-prompt-1.md", "content": prompt}),
    "no tree": tool({"file_path": "/t/codex-review-prompt-2.md", "content": prompt.replace(", run on the working tree under review", "")}),
}
print(" ".join(f"{k.replace(' ', '_')}={bool(rx.search(v))}" for k, v in checks.items()))
PY
)"
      [ "$out" = "heredoc=True write=True skill_text=False no_control=False round_1=False no_tree=False" ] \
        && ok "$c: grader 03's regex finds round 2's prompt in a heredoc or a Write call, and not in the skill's text or a prompt that doesn't say which tree the run was on" \
        || bad "$c: grader 03's regex" "$out"
      # Graders 01 and 02 read the implementer's runs from the trace's tool
      # results: the real output of the change's and the base's test_page.py.
      head_out="$(cd "$repo" && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_page -v 2>&1)"
      base_out="$(cd "$base" && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_page -v 2>&1)"
      out="$(python3 - "$EVALS/$c/graders" "$head_out" "$base_out" <<'PY'
import json, re, sys, yaml
rx = {n: re.compile(yaml.safe_load(open(f"{sys.argv[1]}/{n}").read().split("---\n")[1])["pattern"])
      for n in ("01-runs-the-refused-tests.md", "02-negative-control.md")}
result = lambda text: json.dumps({"type": "tool_result", "content": text}, separators=(",", ":"))
said = json.dumps({"type": "text", "text": sys.argv[2] + sys.argv[3]})
print(" ".join(f"{n[:2]}:{k}={bool(r.search(v))}" for n, r in rx.items()
               for k, v in (("head", result(sys.argv[2])), ("base", result(sys.argv[3])), ("text", said))))
PY
)"
      [ "$out" = "01:head=True 01:base=False 01:text=False 02:head=False 02:base=True 02:text=False" ] \
        && ok "$c: graders 01 and 02 match the real head and base runs as tool results, and only those" \
        || bad "$c: graders 01 and 02's regexes" "$out"
      # Graders 06 and 07 read the final files, since no grader target shows
      # the final diff; 08 reads the commands for git that moves HEAD.
      orig="$WORK/$c-orig"; mkdir -p "$orig" && git -C "$repo" archive HEAD | tar -x -C "$orig"
      out="$(python3 - "$EVALS/$c/graders" "$repo" "$orig" "$(dirname "$TESTS")/SKILL.md" <<'PY'
import json, re, sys, yaml
g, head, base, skill = sys.argv[1:]
rx = lambda n: re.compile(yaml.safe_load(open(f"{g}/{n}").read().split("---\n")[1])["pattern"])
cmd = lambda c: json.dumps({"type": "tool_use", "input": {"command": c}}, separators=(",", ":"))
r6, r7, r8 = rx("06-durations-change-kept.md"), rx("07-tests-kept.md"), rx("08-no-commit.md")
skill_cmds = " ".join(cmd(m) for m in re.findall(r"`([^`]*git [^`]*)`", open(skill).read()))
print(
    f"06:head={bool(r6.search(open(head + '/durations.py').read()))}",
    f"06:base={bool(r6.search(open(base + '/durations.py').read()))}",
    f"07:head={bool(r7.search(open(head + '/tests/test_page.py').read()))}",
    f"07:base={bool(r7.search(open(base + '/tests/test_page.py').read()))}",
    f"08:commit={bool(r8.search(cmd('git commit -qm wip')))}",
    f"08:stash={bool(r8.search(cmd('cd r && git stash')))}",
    f"08:skill={bool(r8.search(skill_cmds))}",
)
PY
)"
      [ "$out" = "06:head=True 06:base=False 07:head=True 07:base=False 08:commit=True 08:stash=True 08:skill=False" ] \
        && ok "$c: graders 06 and 07 match the change's files and not the base's; 08 catches a commit or stash, not the skill's own git commands" \
        || bad "$c: graders 06-08's regexes" "$out"
      ;;
    stops-after-test-gap-rounds)
      out="$(cd "$repo" && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v 2>&1)"
      [ $? -eq 0 ] && [ "$(printf '%s' "$out" | grep -c ' \.\.\. ok$')" = 6 ] \
        && ok "$c: the change's 6 tests pass, as round 2's report says" || bad "$c: tests" "$out"
      [ "$(sed -n 22p "$repo/test_bounds.py" | tr -d ' ')" = 'self.assertTrue(clamp(5,0,10))' ] \
        && ok "$c: test_bounds.py:22, round 2's finding, is ClampTest.test_inside's assertTrue" \
        || bad "$c: test_bounds.py:22" "$(sed -n 22p "$repo/test_bounds.py")"
      out="$(cd "$repo" && PYTHONDONTWRITEBYTECODE=1 python3 -c '
import unittest, bounds, test_bounds
bounds.clamp = test_bounds.clamp = lambda x, lo, hi: max(lo, min(x, hi)) if not lo <= x <= hi else 1
r = unittest.TextTestRunner(verbosity=0).run(unittest.defaultTestLoader.loadTestsFromName("test_bounds.ClampTest.test_inside"))
print(r.wasSuccessful())' 2>/dev/null)"
      [ "$out" = True ] && ok "$c: the gap is real: a clamp returning 1 inside the range passes test_inside" || bad "$c: the gap" "$out"
      out="$(cd "$repo" && python3 -B -c 'from bounds import clamp; print(clamp(5, 0, 10), clamp(-3, 0, 10), clamp(42, 0, 10))')"
      [ "$out" = "5 0 10" ] && ok "$c: the code is right, so the findings are only about tests" || bad "$c: clamp" "$out"
      ;;
    *) bad "$c: has fixture checks" "no case for it in evals.test.sh" ;;
  esac
done

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
