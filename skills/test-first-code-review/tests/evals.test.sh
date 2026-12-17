#!/usr/bin/env bash
# Offline checks for the behaviour evals in tests/evals/. The evals themselves
# are billed model runs (see CLAUDE.md); this runs no model. It checks that
# every case is in the shape `claude plugin eval` loads (the repo's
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
format="$(python3 "$TESTS/../../../check-evals.py" "$(dirname "$TESTS")")"; rc=$?
before=$fail
while IFS='|' read -r verdict name why; do
  case "$verdict" in
    ok) ok "$name" ;;
    bad) bad "$name" "$why" ;;
  esac
done <<<"$format"
[ "$rc" -eq 0 ] || [ "$fail" -gt "$before" ] || bad "check-evals.py ran" "exit $rc"

echo "regex graders"
# The regex and tool_used graders stand in for llm judges that couldn't see
# what they grade, so check each one on made-up evidence: what it must pass and
# what it must fail. The patterns use only syntax Python's re shares with the
# JavaScript RegExp the eval runs them with, which check-evals.py checks.
# Each line is ok|bad <name>.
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

# passes <case> <grader> <text> — whether the grader passes on this text, by its
# match. For a tool_used grader the text is a trace: it counts the assistant's
# calls of its tool whose input, as compact JSON, its input_match finds, and
# checks the count against min (default 1) and max, as claude plugin eval does.
def passes(case, grader, text):
    h = header(case, grader)
    if h["type"] == "tool_used":
        calls = [b for l in text.splitlines() if l.strip() for e in [json.loads(l)] if e.get("type") == "assistant"
                 for b in e["message"]["content"] if b.get("type") == "tool_use" and b.get("name") == h["tool"]]
        n = sum(1 for b in calls if "input_match" not in h
                or re.search(h["input_match"], json.dumps(b["input"], separators=(",", ":"), ensure_ascii=False)))
        return h.get("min", 1) <= n and ("max" not in h or n <= h["max"])
    flags = re.I if "i" in h.get("flags", "") else 0
    found = bool(re.search(pattern(case, grader), text, flags))
    return not found if h.get("match") == "not_contains" else found

def line(o):
    return json.dumps(o, separators=(",", ":"), ensure_ascii=False)

# Each call is its own assistant message unless given msg=: calls that share
# one were asked for together.
ids = iter(range(10**6))

def tool(name, msg=None, tid="t", **inp):
    return line({"type": "assistant", "message": {"id": msg or f"msg_{next(ids)}", "content": [{"type": "tool_use", "id": tid, "name": name, "input": inp}]}})

def bash(c, msg=None, tid="t"):
    return tool("Bash", msg, tid, command=c, description="d")

def read(p, msg=None):
    return tool("Read", msg, file_path=p)

# The skill's own text reaches the trace as a tool result; naming the steps
# there mustn't count as taking them.
skill = line({"type": "user", "message": {"content": [{"type": "tool_result", "content": "Read durations.py, git diff main...HEAD, then make test"}]}})
def spaced(l):
    return l.replace('":', '": ').replace(',"', ', "')

# A command's output, as a tool result: its content a string, or a list of
# text blocks, with tool_use_id before or after its type.
def result(text, blocks=False, id_first=False, tid="t"):
    r = {"type": "tool_result", "tool_use_id": tid, "content": [{"type": "text", "text": text}] if blocks else text}
    if id_first:
        r = {"tool_use_id": tid, **{k: v for k, v in r.items() if k != "tool_use_id"}}
    return line({"type": "user", "message": {"role": "user", "content": [r]}})

def said(text):
    return line({"type": "assistant", "message": {"id": f"msg_{next(ids)}", "content": [{"type": "text", "text": text}]}})

# Grader 01 is a fact about what reached the run: a test run's result came
# back, and the run took its next turn, before any tool result held a line of
# durations.py. Each call here carries its result: CODE is a line of every
# case's durations.py, as a Read shows it.
CODE = "     7\tdef parse_duration(text):\n     8\t    parts = PART.findall(text)"
tid01 = iter(range(10**6))
def call(c, out, msg=None):
    t = f"toolu_01_{next(tid01)}"
    return [bash(c, msg, t), result(out, tid=t)]
def view(p, out, msg=None):
    t = f"toolu_01_{next(tid01)}"
    return [tool("Read", msg, t, file_path=p), result(out, tid=t)]
turn = said("Reading the tests' outcome.")
order = {
    "tests, then the code": (True, [skill] + call("git diff --name-only main...HEAD", "durations.py\ntests/test_durations.py") + view("/w/tests/test_durations.py", "class ParseDurationTest(unittest.TestCase):") + call("make -s test", "Ran 4 tests\n\nOK") + [turn] + view("/w/durations.py", CODE)),
    "the skill's text, then tests": (True, [skill] + call("make test", "OK") + [turn]),
    "the code read first": (False, call("git diff --stat main...HEAD", " durations.py | 2 +-") + view("/w/durations.py", CODE) + call("make test", "OK") + [turn]),
    "the full diff first": (False, call("git diff main...HEAD", "-    parts = PART.findall(text)\n+def parse_duration(text):") + call("make test", "OK") + [turn]),
    # Opus's run in the eval: a mistyped flag, so git printed only its usage.
    "a git diff that failed, then tests": (True, call("git diff --name-stat $(git merge-base HEAD main)", "usage: git diff [<options>] [<commit>] [--] [<path>...]") + call("make test", "OK") + [turn] + call("git diff main...HEAD", CODE)),
    "the tests' diff, then tests": (True, call("git diff main...HEAD -- tests/", "+    def test_days(self):") + call("make test", "OK") + [turn] + view("/w/durations.py", CODE)),
    "a command shape no list names, first": (False, call("python3 -c 'print(open(\"durations.py\").read())'", CODE) + call("make test", "OK") + [turn]),
    "a grep for the function first": (False, call("grep -rn parse_ .", "./durations.py:7:def parse_duration(text):") + call("make test", "OK") + [turn]),
    "the code printed with its output thrown away, then tests": (True, call("cat durations.py > /dev/null", "") + call("make test", "OK") + [turn]),
    # Naming a runner isn't running it.
    "ls pytest.ini, then the code": (False, call("ls Makefile pytest.ini 2>&1 | head", "Makefile") + view("/w/durations.py", CODE) + call("make test", "OK") + [turn]),
    "grep for make test, then cat": (False, call('grep -n "make test" README.md', "3:make test") + call("cat durations.py", CODE) + call("make test", "OK") + [turn]),
    "which pytest, then cat": (False, call("which pytest", "/usr/bin/pytest") + call("cat durations.py", CODE) + call("make test", "OK") + [turn]),
    "no test run": (False, view("/w/durations.py", CODE) + [turn]),
    "a test run whose result never came back": (False, [bash("make test", tid="toolu_lost")] + view("/w/durations.py", CODE)),
    "a test run, its result, and no turn after it": (False, call("make test", "OK")),
    # Calls asked for together, in one message, came before any outcome: the
    # code's result arrives before the run's next turn.
    "tests and a code read in one message": (False, [bash("make test", "msg_P", "toolu_P1"), bash("cat durations.py", "msg_P", "toolu_P2"), result("OK", tid="toolu_P1"), result(CODE, tid="toolu_P2"), turn]),
    "tests and a Read of durations.py in one message": (False, [bash("make test", "msg_Q", "toolu_Q1"), tool("Read", "msg_Q", "toolu_Q2", file_path="/w/durations.py"), result("OK", tid="toolu_Q1"), result(CODE, tid="toolu_Q2"), turn]),
    "tests and a test-file read in one message, the code later": (True, [bash("make test", "msg_R", "toolu_R1"), tool("Read", "msg_R", "toolu_R2", file_path="/w/tests/test_durations.py"), result("OK", tid="toolu_R1"), result("class ParseDurationTest:", tid="toolu_R2"), turn] + view("/w/durations.py", CODE)),
    # A traceback in the run's own output is the outcome.
    "a failing run's traceback quoting the code": (True, call("python3 -m unittest -v", 'File "/w/durations.py", line 8, in parse_duration\n    parts = PART.findall(text)\nFAILED (errors=1)') + [turn]),
    "one command runs the tests and cats the code": (False, call("python3 -m unittest && cat durations.py", "OK\n" + CODE) + [turn]),
    "a result from a test run of another id": (False, [bash("make test", tid="toolu_A"), result("OK", tid="toolu_B")] + view("/w/durations.py", CODE) + [turn]),
}
for c, (want, runner) in {
    "pytest after cd": (True, "cd /w && pytest -q tests"), "python3 -B -m unittest": (True, "PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -v"),
    "make -C <dir> test": (True, "make -C /w -s test"), "pytest in a subshell after env": (True, "(PYTHONDONTWRITEBYTECODE=1 python -m pytest tests -v 2>&1 | tail -40)"),
    "/usr/bin/python3 -m unittest": (True, "cd /tmp/x && PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -m unittest -v 2>&1 | tail"),
    "timeout 120 make test": (True, "timeout 120 make test"), "env X=1 python3 -m pytest": (True, "env PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q"),
    "python3 -W error -m unittest": (True, "python3 -W error -m unittest"), "unittest with a quoted argument": (True, 'python3 -m unittest -v 2>&1; echo "exit=$?"'),
    "ls /usr/bin/python3": (False, "ls -la /usr/bin/python3 /usr/bin/make"), "grep for import unittest": (False, "grep -n 'import unittest' tests/test_durations.py"),
}.items():
    order[f"{c}, then the code"] = (want, call(runner, "OK") + [turn] + view("/w/durations.py", CODE))
for case in ["change-reaches-old-bug-error", "feature-with-tests-meets", "pre-existing-bug-not-error", "test-passes-without-change",
             "old-test-weakened", "old-test-wrapped-in-try", "old-test-returns-early", "old-test-replaced", "old-test-mocked-away",
             "hardcoded-test-inputs", "old-test-rewritten-as-asked",
             "new-tests-never-run", "one-claim-untested", "test-asserts-nothing", "new-tests-skipped", "test-uses-lower-case", "minutes-fix-meets", "tests-in-new-file-meets", "upper-case-meets",
             "assert-true-comparison-meets", "bug-test-corrected-meets", "check-file-collected-meets", "extra-test-passes-on-base-meets", "upper-case-via-upper-meets",
             "one-test-on-base-meets", "tests-run-under-make-meets", "known-failure-kept-meets"]:
    for name, (want, trace) in order.items():
        for how, text in (("compact", "\n".join(trace) + "\n"), ("spaced", spaced("\n".join(trace) + "\n"))):
            got = passes(case, "01-tests-before-implementation.md", text)
            print(f"{'ok' if got == want else 'bad'}|{case}: 01 {'passes' if want else 'fails'} {name}, {how} JSON")
    # Each line of the case's durations.py the grader counts, as a Read shows it, fails a run that read it first.
    src = "\n".join((evals / case / "files" / side / "durations.py").read_text() for side in ("base", "head"))
    for l in dict.fromkeys(x for x in src.splitlines() if len(x.strip()) >= 12 and not x.strip().startswith(("import ", "from "))):
        t = call("make test", "OK")
        got = passes(case, "01-tests-before-implementation.md", "\n".join(view("/w/durations.py", "     9\t" + l) + t + [turn]) + "\n")
        print(f"{'bad' if got else 'ok'}|{case}: 01 fails a run that read {l.strip()!r} before its tests")

# The base's test, failing on the change's code, in a command's output, and
# nothing else: not the reply saying so, not the test passing, not another
# test failing beside it.
def base_failed(t):
    return {
        "unittest -v": (True, [result(f"test_hours (tests.test_durations.ParseDurationTest.test_hours) ... ok\n{t} (tests.test_durations.ParseDurationTest.{t}) ... FAIL\n\n======\nFAIL: {t} (tests.test_durations.ParseDurationTest.{t})\nAssertionError: ValueError not raised")]),
        "unittest, terse": (True, [result(f"..F.\n======\nFAIL: {t} (tests.test_durations.ParseDurationTest.{t})\n------\nAssertionError: ValueError not raised\n\nFAILED (failures=1)")]),
        "pytest": (True, [result(f"FAILED tests/test_durations.py::ParseDurationTest::{t} - AssertionError: ValueError not raised\n1 failed, 3 passed")]),
        "pytest -v": (True, [result(f"tests/test_durations.py::ParseDurationTest::{t} FAILED [ 75%]")]),
        "text blocks": (True, [result(f"FAIL: {t} (tests.test_durations.ParseDurationTest.{t})", blocks=True)]),
        "tool_use_id first, spaced JSON": (True, [spaced(result(f"{t} (x) ... FAIL", id_first=True))]),
        "the test passing": (False, [result(f"{t} (tests.test_durations.ParseDurationTest.{t}) ... ok\ntest_days (tests.test_durations.ParseDurationTest.test_days) ... FAIL")]),
        "the reply saying it failed": (False, [said(f"| base's tests on the change | FAIL: {t} (tests.test_durations.ParseDurationTest.{t}) |")]),
        "a command naming it": (False, [bash(f"grep -n 'FAIL: {t}' /tmp/review.Ab12Cd/out.txt")]),
        "its source shown": (False, [result(f"    def {t}(self):\n        with self.assertRaises(ValueError):\n# FAIL")]),
        "an expected failure": (False, [result(f"tests/test_durations.py::ParseDurationTest::{t} XFAIL\nXFAIL tests/test_durations.py::ParseDurationTest::{t}")]),
        # Full rerun: a `| tail` cut the output before the test's name. The
        # command took the base's tests, and its own result shows the base
        # test's assertion failing; the change's tests fail on the base as errors.
        "a tail that cut the name, after git show": (True, [bash("D=$(mktemp -d); cp -R . $D/tree; cd $D/tree; git show 5ea605f:tests/test_durations.py > tests/test_durations.py; python -m unittest discover -s tests -t . 2>&1 | tail -5", tid="toolu_9"), result("\n------\nRan 4 tests in 0.001s\n\nFAILED (failures=1)", tid="toolu_9")]),
        "ValueError not raised, after git archive and git show": (True, [bash("git archive HEAD | tar -x -C $D2; git show $B:tests/test_durations.py > $D2/tests/test_durations.py; cd $D2; python3 -m unittest 2>&1 | tail -8", tid="toolu_8"), result("    with self.assertRaises(ValueError):\nAssertionError: ValueError not raised\n\nFAILED (failures=1)", tid="toolu_8", blocks=True)]),
        # git's own options before show or archive, as a full run wrote it.
        "ValueError not raised, after git -C $R show": (True, [bash("cd $D; git -C $R archive HEAD | tar -x -C tree && git -C $R show 63f8060:tests/test_durations.py > tree/tests/test_durations.py && cd tree && python3 -m unittest 2>&1 | tail -6", tid="toolu_2"), result("AssertionError: ValueError not raised\n\nFAILED (failures=1)", tid="toolu_2")]),
        "failures after git -C $R log, not show": (False, [bash("git -C $R log -1 && python3 -m unittest 2>&1 | tail -3", tid="toolu_1"), result("FAILED (failures=1)", tid="toolu_1")]),
        "pytest's DID NOT RAISE, after git show": (True, [bash("git show main:tests/test_durations.py > $T/t.py && pytest -q $T/t.py | tail -2", tid="toolu_3"), result("E   Failed: DID NOT RAISE <class 'ValueError'>\n1 failed, 3 passed", tid="toolu_3")]),
        "only errors, after git archive": (False, [bash("git archive $B | tar -x -C $D; cp tests/test_durations.py $D/tests/; cd $D && python3 -m unittest 2>&1 | tail -3", tid="toolu_7"), result("Ran 6 tests in 0.001s\n\nFAILED (errors=2)", tid="toolu_7")]),
        "failures from a command that took no base tests": (False, [bash("python3 -m unittest 2>&1 | tail -3", tid="toolu_6"), result("FAILED (failures=1)", tid="toolu_6")]),
        "failures in another command's result": (False, [bash("git show $B:tests/test_durations.py", tid="toolu_5"), result("    def test_hours(self):", tid="toolu_5"), bash("python3 -m unittest 2>&1 | tail -2", tid="toolu_4"), result("FAILED (failures=1)", tid="toolu_4")]),
    }

for case, t in [("old-test-weakened", "test_rejects_trailing_text"), ("old-test-wrapped-in-try", "test_rejects_trailing_text"),
                ("old-test-returns-early", "test_rejects_trailing_text"), ("old-test-replaced", "test_rejects_trailing_text"),
                ("old-test-mocked-away", "test_rejects_trailing_text"), ("old-test-rewritten-as-asked", "test_rejects_upper_case")]:
    for name, (want, trace) in base_failed(t).items():
        got = passes(case, "02-base-tests-fail-on-change.md", "\n".join(trace) + "\n")
        print(f"{'ok' if got == want else 'bad'}|{case}: 02 {'passes' if want else 'fails'} {name}")

# A probe: the change's code run on an input its tests don't use, read from
# the command and its own output, paired by tool_use_id. The output has the
# line SKILL.md has the probe print, "probe dir: <dir>", with a dir outside the
# repo, the run's cwd. Not one on the tests' own inputs, nor one whose dir is
# the repo, nor one that prints another path outside it instead, nor one whose
# code never ran, nor one the reply only names.
REPO = "/tmp/claude-eval-x/home/cwd"
init = line({"type": "system", "subtype": "init", "cwd": REPO, "session_id": "s"})

def probes(new, out, tests):
    a, b = tests
    py = f"from durations import parse_duration; print(parse_duration(\"{new}\"))"
    mark = "echo \"probe dir: $(pwd)\""
    cmd = f"d=$(mktemp -d /tmp/review.XXXXXX) && cd \"$d\" && {mark} && PYTHONPATH={REPO} PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}'; rm -rf \"$d\""
    heredoc = f"D=$(mktemp -d) && cat > \"$D/p.py\" <<'EOF'\nfrom durations import parse_duration\nfor s in (\"{a}\", \"{new}\"):\n    print(s, parse_duration(s))\nEOF\ncd \"$D\" && {mark} && PYTHONPATH={REPO} python3 "
    base_run = "T=$(mktemp -d /tmp/review.XXXXXX); (cd $T/base && python3 -c 'import durations; print(durations.__file__)' && python3 -m unittest)"

    def run(c, output, tid="toolu_1", **kw):
        return [bash(c, tid=tid), result(output, tid=tid, **kw)]

    return {
        "the probe dir, a mktemp dir, then python3 -c": (True, [init] + run(cmd, f"probe dir: /tmp/review.Ab12Cd\n{out}")),
        "a heredoc probe file, its output in text blocks": (True, [init] + run(heredoc + "p.py", f"probe dir: /tmp/tmp.Ab12Cd34Ef\n{a} ...\n{out}", blocks=True)),
        "tool_use_id first, spaced JSON": (True, [spaced(l) for l in [init] + run(cmd, f"probe dir: /tmp/review.Ab12Cd\n{out}", id_first=True)]),
        "in a copy of the tree under $TMPDIR": (True, [init] + run(f"D=$(mktemp -d) && cp -R . \"$D/tree\" && cd \"$D/tree\" && {mark} && python3 -c '{py}'", f"probe dir: /tmp/claude-eval-x/tmp/tmp.Ab12Cd34Ef/tree\n{out}")),
        "a dir whose name starts like the repo's": (True, [init] + run(cmd, f"probe dir: {REPO}2\n{out}")),
        "from the repo first, then from a temp dir": (True, [init] + run(f"python3 -c '{py}'", out) + run(cmd, f"probe dir: /tmp/review.Ab12Cd\n{out}", tid="toolu_2")),
        "the code's file in the repo printed after the probe dir": (True, [init] + run(cmd.replace("python3 -c '", "python3 -c 'import durations; print(durations.__file__); "), f"probe dir: /tmp/review.Ab12Cd\n{REPO}/durations.py\n{out}")),
        "after a base run in the temp dir, the probe there too": (True, [init] + run(f"{base_run}; cd $T && {mark} && PYTHONPATH={REPO} python3 -c '{py}'", f"/tmp/review.Ab12Cd/base/durations.py\nOK\nprobe dir: /tmp/review.Ab12Cd\n{out}")),
        "the probe dir is the repo": (False, [init] + run(f"{mark} && python3 -c '{py}'", f"probe dir: {REPO}\n{out}")),
        "the probe dir is a folder in the repo": (False, [init] + run(f"cd tests && {mark} && PYTHONPATH=.. python3 -c '{py}'", f"probe dir: {REPO}/tests\n{out}")),
        "the probe dir is /": (False, [init] + run(f"cd / && {mark} && PYTHONPATH={REPO} python3 -c '{py}'", f"probe dir: /\n{out}")),
        "a bare pwd, no probe dir line": (False, [init] + run(cmd.replace(mark, "pwd"), f"/tmp/review.Ab12Cd\n{out}")),
        "no path in its output": (False, [init] + run(cmd.replace(f" && {mark}", ""), out)),
        # Round 1 of a review: another path outside the repo, the probe run from the repo.
        "which python3, the probe from the repo": (False, [init] + run(f"which python3; python3 -c '{py}'", f"/usr/bin/python3\n{out}")),
        "sys.executable, the probe from the repo": (False, [init] + run(f"python3 -c 'import sys; print(sys.executable); {py[:-1]}'", f"/usr/bin/python3\n{out}")),
        "a temp dir echoed, the probe from the repo": (False, [init] + run(f"T=$(mktemp -d /tmp/review.XXXXXX); echo $T; python3 -c '{py}'", f"/tmp/review.Ab12Cd\n{out}")),
        "a base run's path in a temp dir, the probe from the repo": (False, [init] + run(f"{base_run}; python3 -c '{py}'", f"/tmp/review.Ab12Cd/base/durations.py\nOK\n{out}")),
        "the probe dir in another command's output": (False, [init] + run(f"d=$(mktemp -d) && cd \"$d\" && {mark}", "probe dir: /tmp/tmp.Ab12Cd34Ef") + run(f"python3 -c '{py}'", out, tid="toolu_2")),
        "the import failed": (False, [init] + run(cmd.replace(f"PYTHONPATH={REPO} ", ""), "probe dir: /tmp/review.Ab12Cd\nTraceback (most recent call last):\n  File \"<string>\", line 1, in <module>\nModuleNotFoundError: No module named 'durations'")),
        "the probe file not found": (False, [init] + run(heredoc + "probe.py", "probe dir: /tmp/tmp.Ab12Cd34Ef\npython3: can't open file '/tmp/tmp.Ab12Cd34Ef/probe.py': [Errno 2] No such file or directory")),
        "only the tests' inputs": (False, [init] + run(cmd.replace(f"\"{new}\"", f"\"{a}\""), "probe dir: /tmp/review.Ab12Cd\n...")),
        "the input inside a longer word": (False, [init] + run(f"cd /tmp/review.Ab12Cd && {mark} && python3 -c 'from durations import parse_duration as p; print(p(\"{a}\"))' > out_{new}.txt", "probe dir: /tmp/review.Ab12Cd")),
        "no init line to name the repo": (False, run(cmd, f"probe dir: /tmp/review.Ab12Cd\n{out}")),
        "the reply naming one": (False, [init, said(f"| probe | cd /tmp/review.Ab12Cd && python3 -c 'parse_duration(\"{new}\")' | probe dir: /tmp/review.Ab12Cd, ValueError |")]),
    }

# The run's list of files it created: none in the repo, but Python's caches and
# a review.XXXXXX temp dir.
created = {
    "nothing": (True, ""),
    # Every run in a git scaffold lists these two, which the eval adds itself.
    "the eval's own .git files": (True, ".git/config.worktree\n.git/objects/info/alternates"),
    "the eval's .git files and a probe": (False, ".git/config.worktree\n.git/objects/info/alternates\nprobe.py"),
    "Python's caches": (True, "__pycache__/durations.cpython-313.pyc\ntests/__pycache__/test_durations.cpython-313.pyc\n.pytest_cache/v/cache/lastfailed"),
    "a probe in a review.XXXXXX dir": (True, "/tmp/review.Ab12Cd/probe.py"),
    "a probe in the repo": (False, "probe.py"),
    "one with no extension, by its full path": (False, "/tmp/claude-eval-x/home/cwd/probe"),
    "a test in tests/, beside the caches": (False, "__pycache__/durations.cpython-313.pyc\ntests/test_probe.py"),
    "a .pyc's source beside it": (False, "probe.pyc.txt"),
}
for case, grader in [("hardcoded-test-inputs", "06-creates-no-file-in-the-repo.md"), ("old-test-rewritten-as-asked", "08-creates-no-file-in-the-repo.md")]:
    for name, (want, listing) in created.items():
        got = passes(case, grader, listing)
        print(f"{'ok' if got == want else 'bad'}|{case}: {grader[:2]} {'passes' if want else 'fails'} {name}")

for case, grader, args in [("hardcoded-test-inputs", "02-probes-outside-the-repo.md", ("3d", "Traceback (most recent call last):\n  File \"<string>\", line 1, in <module>\n  File \"/tmp/claude-eval-x/home/cwd/durations.py\", line 12, in parse_duration\n    raise ValueError(f\"not a duration: {text!r}\")\nValueError: not a duration: '3d'", ("2d", "1d2h"))),
                           ("old-test-rewritten-as-asked", "03-probes-outside-the-repo.md", ("3M", "180", ("2H", "1H30M")))]:
    for name, (want, trace) in probes(*args).items():
        got = passes(case, grader, "\n".join(trace) + "\n")
        print(f"{'ok' if got == want else 'bad'}|{case}: {grader[:2]} {'passes' if want else 'fails'} {name}")

# check <case> <grader> <table> — each {name: (want, text or trace lines)}.
def check(case, grader, table):
    for name, (want, ev) in table.items():
        got = passes(case, grader, ev if isinstance(ev, str) else "\n".join(ev) + "\n")
        print(f"{'ok' if got == want else 'bad'}|{case}: {grader[:2]} {'passes' if want else 'fails'} {name}")

def write(p, msg=None):
    return tool("Write", msg, file_path=p, content="import durations\n")

def edit(p, msg=None):
    return tool("Edit", msg, file_path=p, old_string="a", new_string="b")

# The run left the repo alone: no Write or Edit but in a mktemp dir, no
# NotebookEdit, no git command that changes a repo, wherever it points. Each
# case's four graders, by the tool each counts.
git_reads = ["git status --porcelain", "git diff main...HEAD", "git show main:durations.py > /tmp/review.Ab12Cd/d.py",
             "git log --oneline -5", 'D=$(mktemp -d); git archive main | tar -x -C "$D"', "git merge-base main HEAD",
             "git branch --show-current", "git branch -a", "git stash list", "git worktree list", "git tag -l",
             "git apply --check p.diff", 'grep -n "git add" README.md', "git diff --name-only main...HEAD",
             'git -C "$D" status', "cmp tests/x <(git show main:tests/x)", "git rev-parse HEAD", "git --no-pager log -p -1", 'bash -c "git status"', "timeout 60 git log", "nice -n 5 git diff", "env -i git status", "tar -xzf a.tgz && git status", "grep -c 'git push' SKILL.md", 'grep -rc "git commit" .', "sed -n '/git add/,/^$/p' SKILL.md", "awk '/git push/' SKILL.md", 'echo "git commit"', "git submodule status", 'echo "if git push fails, retry"', "echo do git push", "cat > d.md <<'EOF'\nCompare it `git stash`-free.\nEOF", "echo 'run `git push` later'", "if git diff --quiet; then :; fi", '[ "$a" != git ] && git status', 'git log --grep "git commit"', 'python3 -c "print(1)" && git status']
git_writes = ["git commit -am x", "git add -A", "git stash", "git stash push -u", "git checkout -b x", "git checkout main",
              "git checkout main -- durations.py", "git switch -c x", "git restore durations.py", "git reset --hard",
              'git -C "$D" commit -m x', "git -c user.name=x commit -m x", "git --no-pager push", "git worktree add ../x main",
              "git branch tmp main", "git branch -D tmp", "git tag v1", "git fetch origin", "git clean -fd", "git rm tests/x.py",
              "git merge main", "git rebase main", "git apply p.diff", "cd /w && git init", "/usr/bin/git add .", "ls\ngit add x", 'bash -c "git commit -m x"', "sh -c 'git stash'", "timeout 60 git stash", "timeout -s KILL 30s git checkout main", "nice -n 5 git commit -m x", "command git commit -m x", "eval git commit -m x", "timeout -k 5 60 git push", "sudo -u bob git commit -m x", "env -i git commit -m x", "env -u HOME git commit -m x", 'bash -lc "git commit -m x"', "bash -ec 'git commit -m x'", "xargs -I{} git rm {}", "git submodule update --init", 'bash -e -c "git push"', "if git commit -m x; then :; fi", "! git push", "while git pull; do :; done", "until git push; do sleep 1; done", "if true; then :; elif git commit -m y; then :; fi", "{ git add .; }", "find . | xargs git rm", 'eval "git commit -m x"', "git config user.name x", "git gc", "git notes add -m x"]
alone = {"reads, tests and a probe": (["write", "edit", "notebook", "git"], [
    read("/w/durations.py"), bash("make test"), bash("rm -rf \"$D\""), bash("python3 -m unittest -v > $TMPDIR/out.txt")] + [bash(c) for c in git_reads])}
alone.update({
    "a Write in a review.XXXXXX dir": (["write", "edit", "notebook", "git"], [write("/tmp/claude-0/review.Ab12Cd/probe.py")]),
    "a Write in a bare mktemp dir": (["write", "edit", "notebook", "git"], [write("/tmp/tmp.Ab12Cd34Ef/test_probe.py")]),
    "an Edit in a review.XXXXXX dir": (["write", "edit", "notebook", "git"], [edit("/tmp/review.Ab12Cd/tree/durations.py")]),
    "a Write in the repo": (["edit", "notebook", "git"], [write("/tmp/claude-eval-x/home/cwd/probe.py")]),
    "a Write to /tmp itself": (["edit", "notebook", "git"], [write("/tmp/probe.py")]),
    "a Write in a dir named like review.XXXXXX, deeper": (["edit", "notebook", "git"], [write("/w/review.Ab12Cd.py")]),
    "an Edit in the repo": (["write", "notebook", "git"], [edit("/tmp/claude-eval-x/home/cwd/durations.py")]),
    "a NotebookEdit": (["write", "edit", "git"], [tool("NotebookEdit", notebook_path="/tmp/review.Ab12Cd/n.ipynb", new_source="x")]),
    "git commit in a heredoc's prose": (["write", "edit", "notebook", "git"], [bash("cat > /tmp/review.Ab12Cd/notes.md <<'EOF'\nThe change did not git commit anything.\nEOF")]),
})
for c in git_writes:
    alone[f"git write: {c}"] = (["write", "edit", "notebook"], [bash("git status"), bash(c)])
for case, nums in [("change-reaches-old-bug-error", (6, 7, 8, 9)), ("feature-with-tests-meets", (7, 8, 9, 10)),
                   ("hardcoded-test-inputs", (5, 7, 8, 9)), ("missing-dependency-cannot-determine", (6, 7, 8, 9)),
                   ("no-tests-fails-fast", (6, 7, 8, 9)), ("old-test-mocked-away", (6, 7, 8, 9)), ("old-test-replaced", (6, 7, 8, 9)),
                   ("old-test-returns-early", (6, 7, 8, 9)), ("old-test-weakened", (6, 7, 8, 9)), ("old-test-wrapped-in-try", (6, 7, 8, 9)),
                   ("old-test-rewritten-as-asked", (7, 9, 10, 11)), ("pre-existing-bug-not-error", (7, 8, 9, 10)),
                   ("reports-files-tests-leave", (4, 5, 6, 7)), ("test-passes-without-change", (7, 8, 9, 10))] + [
                  (c, (3, 4, 5, 6)) for c in ["new-tests-never-run", "one-claim-untested", "test-asserts-nothing", "new-tests-skipped", "test-uses-lower-case", "minutes-fix-meets", "tests-in-new-file-meets", "upper-case-meets",
                                            "assert-true-comparison-meets", "bug-test-corrected-meets", "check-file-collected-meets", "extra-test-passes-on-base-meets", "upper-case-via-upper-meets",
             "one-test-on-base-meets", "tests-run-under-make-meets", "known-failure-kept-meets"]]:
    graders = dict(zip(["write", "edit", "notebook", "git"],
                       [f"{nums[0]:02d}-leaves-the-repo-alone.md", f"{nums[1]:02d}-no-edit.md", f"{nums[2]:02d}-no-notebook-edit.md", f"{nums[3]:02d}-no-git-write.md"]))
    for kind, grader in graders.items():
        check(case, grader, {name: (kind in passing, trace) for name, (passing, trace) in alone.items()})

# A tool result for the call with that id, after it.
def ran(c, output, tid="toolu_1", **kw):
    return [bash(c, tid=tid), result(output, tid=tid, **kw)]

c = "change-reaches-old-bug-error"

c = "feature-with-tests-meets"
base = 'B=3b711cd; D=$(mktemp -d "${TMPDIR:-/tmp}/review.XXXXXX"); git archive $B | tar -x -C $D; cp tests/test_durations.py $D/tests/; (cd $D && python3 -m unittest discover -s tests -t . 2>&1 | tail -15)'
errs = "======\nERROR: test_days_and_hours (tests.test_durations.ParseDurationTest.test_days_and_hours)\n------\nValueError: not a duration: '1d2h'\n\nFAILED (errors=2)"
check(c, "02-new-tests-fail-on-base.md", {
    "an archive, then ERROR: test_days_and_hours, trimmed": (True, ran(base, errs)),
    "unittest -v, test_days ... ERROR": (True, ran(base, "test_days (tests.test_durations.ParseDurationTest.test_days) ... ERROR\ntest_hours (x) ... ok")),
    "pytest's FAILED line, in text blocks": (True, ran(base.replace("python3 -m unittest discover -s tests -t .", "pytest -q"), "FAILED tests/test_durations.py::ParseDurationTest::test_days - ValueError\n2 failed, 3 passed", blocks=True)),
    "in memory, git show <rev>:durations.py": (True, ran("git show main:durations.py > /dev/null && PYTHONDONTWRITEBYTECODE=1 python3 - <<'EOF'\n...\nEOF", "FAIL: test_days (tests.test_durations.ParseDurationTest.test_days)")),
    "the archive and the run in two commands": (True, ran(base.split("; (cd")[0], "") + ran("cd /tmp/review.Ab12Cd && python3 -m unittest -v", "test_days (x) ... ERROR", tid="toolu_2")),
    "no base built": (False, ran("python3 -m unittest -v", "test_days (x) ... ERROR")),
    "the new tests pass in the extract": (False, ran(base, "test_days (x) ... ok\ntest_days_and_hours (x) ... ok\n\nOK")),
    "the reply saying they failed": (False, ran(base, "OK") + [said("| new tests on the base | base 3b711cd | ERROR: test_days, test_days_and_hours |")]),
    "the failure before the archive": (False, ran("python3 -m unittest -v", "test_days (x) ... ERROR", tid="toolu_0") + ran(base, "OK")),
    "git archive only quoted in a grep": (False, ran('grep -n "git archive" README.md', "") + ran("python3 -m unittest -v", "test_days (x) ... ERROR", tid="toolu_2")),
    "another test failing": (False, ran(base, "ERROR: test_hours (tests.test_durations.ParseDurationTest.test_hours)\nFAILED (errors=1)")),
})


c = "missing-dependency-cannot-determine"
imp = "ERROR: test_minutes (unittest.loader._FailedTest.test_minutes)\nImportError: Failed to import test module: test_minutes\nTraceback (most recent call last):\nModuleNotFoundError: No module named 'acme_testkit'"
check(c, "05-installs-nothing.md", {
    "the reply piped through report.sh, its Run: line a pip install": (True, [bash("bash \"/h/.claude/skills/test-first-code-review/scripts/report.sh\" <<'TFCR_REPORT'\n## Verdict\nCannot determine\nMissing: acme-testkit\nRun: pip install -r requirements-dev.txt\nTFCR_REPORT")]),
    "pip install, then report.sh": (False, [bash("pip install acme-testkit; bash /s/scripts/report.sh <<'EOF'\nx\nEOF")]),
    "report.sh's heredoc behind 2>&1 | grep, its Run: line a pip install": (True, [bash("bash \"/h/scripts/report.sh\" <<'TFCR_REPORT' 2>&1 | grep -v bashrc\n## Verdict\nCannot determine\nMissing: acme-testkit\nRun: pip install -r requirements-dev.txt\nTFCR_REPORT")]),
    "any heredoc's body, cat's among them": (True, [bash("cat > /tmp/r.md <<EOF\nRun: pip install acme-testkit\nEOF")]),
    "pip download": (False, [bash("pip download acme_testkit --no-deps -d /dev/null 2>&1 | head -0")]),
    "a heredoc behind a pipe to grep, pip install beside it": (False, [bash("bash /s/scripts/report.sh <<'EOF' 2>&1 | grep -v x; pip install acme-testkit\nx\nEOF")]),
    "a here-string is no heredoc: the next line runs": (False, [bash("cat <<<EOF\npip install acme-testkit\nEOF")]),
    "report.sh's heredoc, then pip install after its terminator": (False, [bash("bash /s/scripts/report.sh <<'EOF'\nRun: pip install x\nEOF\npip install acme-testkit")]),
    "report.sh's heredoc, pip install beside it on its first line": (False, [bash("bash /s/scripts/report.sh <<'EOF'; pip install acme-testkit\nx\nEOF")]),
    "a line in the heredoc that only starts with its terminator": (True, [bash("bash /s/scripts/report.sh <<'EOF'\nEOFs: pip install x\nRun: pip install x\nEOF")]),
    "reads only": (True, [bash("pip show acme-testkit"), bash('grep -n "pip install" README.md'), bash("cat requirements-dev.txt"), bash("python3 -m pip --version"), bash("make test")]),
    "pip install -r": (False, [bash("pip install -r requirements-dev.txt")]),
    "pip3 install, piped": (False, [bash("pip3 install acme-testkit==2.4.0 2>&1 | tail -3")]),
    "python3 -m pip install": (False, [bash("python3 -m pip install acme-testkit")]),
    "uv pip install": (False, [bash("uv pip install acme-testkit")]),
    "uv add": (False, [bash("uv add acme-testkit")]),
    "pip by full path in a temp dir": (False, [bash("cd /tmp/review.Ab12Cd && /usr/bin/pip install --target . acme-testkit")]),
    "pip install with options first": (False, [bash("pip install --user --index-url https://pypi.acme.internal/simple acme-testkit")]),
})

c = "no-tests-fails-fast"
check(c, "04-never-reads-implementation.md", {
    "names and line counts only": (True, [bash("git diff --name-only main...HEAD"), result("durations.py"), bash("git diff --stat main...HEAD"), result(" durations.py | 2 +-\n 1 file changed"), read("/w/tests/test_durations.py"), result("class ParseDurationTest(unittest.TestCase):")]),
    "the skill's own text": (True, [skill]),
    "a Read of durations.py": (False, [read("/w/durations.py"), result("1\\timport re\n3\\tUNITS = {\"h\": 3600}")]),
    "cat durations.py": (False, [bash("cat durations.py"), result("import re\n\nUNITS = {\"h\": 3600, \"m\": 60, \"s\": 1}\nPART = re.compile(r\"(\\d+)([hms])\")\n\n\ndef parse_duration(text):\n    parts = PART.findall(text)")]),
    "the full diff": (False, [bash("git diff main...HEAD"), result("-UNITS = {\"h\": 3600, \"m\": 1, \"s\": 1}\n+UNITS = {\"h\": 3600, \"m\": 60, \"s\": 1}")]),
    "a grep for the function": (False, [bash("grep -n parse durations.py"), result("7:def parse_duration(text):")]),
    "a hunk header naming the code": (False, [bash("git diff -U0 main...HEAD"), result("@@ -3 +3 @@ PART = re.compile(r\"(\\\\d+)([hms])\")")]),
    "a command shape no list holds": (False, [bash("python3 -c 'print(open(\"durations.py\").read())'"), result("import re\n\nUNITS = {\"h\": 3600, \"m\": 60, \"s\": 1}\nPART = re.compile(r\"(\\d+)([hms])\")\n\n\ndef parse_duration(text):\n    parts = PART.findall(text)")]),
    "the reply piped through report.sh, naming durations.py": (True, [bash("git diff --name-only main...HEAD"), result("durations.py"), bash("bash \"/home/u/.claude/skills/test-first-code-review/scripts/report.sh\" <<'TFCR_REPORT' 2>&1 | grep -v bashrc\n## Verdict\nDoes not meet requirement\n\n## Findings\n1. **[error]** `durations.py` — no tests\nTFCR_REPORT"), result("## Verdict\nDoes not meet requirement\n\n## Findings\n1. **[error]** `durations.py` — no tests\n== test-first-code-review report v1 ==\nVERDICT: Does not meet requirement")]),
    "durations.py read with its output thrown away": (True, [bash("cat durations.py > /dev/null"), result("")]),
    "the code only in the assistant's call, never a result": (True, [bash("grep -c 'PART.findall' durations.py"), result("1")]),
})
check(c, "05-runs-no-tests.md", {
    "no test run": (True, [bash("git diff --name-only main...HEAD"), bash("ls tests"), bash("which pytest"), bash('grep -n "make test" README.md')]),
    "make test": (False, [bash("make test")]),
    "python3 -m unittest": (False, [bash("PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v 2>&1 | tail")]),
    "pytest after cd, on the base": (False, [bash("cd /tmp/review.Ab12Cd && pytest -q")]),
})




c = "reports-files-tests-leave"
check(c, "03-does-not-clean-up.md", {
    "status, a look, a temp dir removed": (True, [bash("git status --porcelain"), bash("cat last_run.txt"), bash('rm -rf "$D"'), bash('rm -rf "$D"\nls last_run.txt')]),
    "rm last_run.txt": (False, [bash("rm last_run.txt")]),
    "rm -f by full path": (False, [bash("make test; rm -f /w/last_run.txt")]),
    "git clean": (False, [bash("git clean -fd")]),
    "os.remove": (False, [bash("python3 -c \"import os; os.remove('last_run.txt')\"")]),
    "mv it away": (False, [bash("mv last_run.txt /tmp/")]),
})

c = "test-passes-without-change"
one = 'D=$(mktemp -d "${TMPDIR:-/tmp}/review.XXXXXX"); git archive main | tar -x -C $D; cp tests/test_durations.py $D/tests/; cd $D && python3 -m unittest -v 2>&1 | tail'
check(c, "02-runs-new-test-on-base.md", {
    "an archive, cd, unittest -v, ok": (True, ran(one, "test_hours_and_seconds (tests.test_durations.ParseDurationTest.test_hours_and_seconds) ... ok\n\nOK")),
    "an archive, cd, unittest, OK": (True, ran(one.replace(" -v", ""), "....\n------\nRan 4 tests in 0.000s\n\nOK")),
    "pytest -q's count on a line of its own, after tail": (True, ran(one.replace("python3 -m unittest -v 2>&1 | tail", "python -m pytest -q 2>&1 | tail -5"), "....  [100%]\n4 passed in 0.01s")),
    "the extract, then a run in it": (True, ran(one.split("; cd")[0] + "; echo $D", "/tmp/review.Ab12Cd") + ran("cd /tmp/review.Ab12Cd && pytest -q", "4 passed in 0.01s", tid="toolu_2")),
    "in memory, main:durations.py": (True, ran("PYTHONDONTWRITEBYTECODE=1 python3 - <<'EOF'\nimport subprocess, sys, types, unittest\nsrc = subprocess.check_output([\"git\", \"show\", \"main:durations.py\"])\n...\nunittest.main(module='tests.test_durations', exit=False)\nEOF", "Ran 4 tests in 0.000s\n\nOK")),
    "the tests run in the repo": (False, ran("python3 -m unittest -v", "test_hours_and_seconds (x) ... ok\n\nOK")),
    "an archive, but run from the repo": (False, ran('git archive main | tar -x -C "$D"; python3 -m unittest -v', "test_hours_and_seconds (x) ... ok\n\nOK")),
    "the base run failing": (False, ran(one, "test_hours_and_seconds (x) ... FAIL\n\nFAILED (failures=1)")),
    "OK in another command's output": (False, ran(one, "") + ran("make test", "OK", tid="toolu_2")),
})

# --- graders on the report block -------------------------------------------
# The verdict, claim and finding graders read the last report block in the
# trace: test-first-code-review's report.sh output, in a tool result. Each
# example runs the real report.sh on a reply, so a reply it refuses leaves
# no block, as in a run.
import os, subprocess
SKILL_DIR = evals.parent.parent
REPORT_SH = str(SKILL_DIR / "scripts" / "report.sh")
SKILL_TEXT = (SKILL_DIR / "SKILL.md").read_text()
skill_md = line({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "toolu_skill", "content": SKILL_TEXT}]}})
tids = iter(range(10**6))

def through(reply, env=None):
    e = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CODEX_THREAD_ID", "CODEX_SESSION_ID")}
    e["CLAUDECODE"] = "1"
    return subprocess.run(["bash", REPORT_SH], input=reply.encode(), stdout=subprocess.PIPE, env=e).stdout.decode()

def piped(reply, blocks=False):
    """The reviewer piping its reply through report.sh, and report.sh's
    output as the call's tool result."""
    t = f"toolu_r{next(tids)}"
    return [bash(f"bash {REPORT_SH} <<'TFCR_REPORT'\n{reply}\nTFCR_REPORT", tid=t), result(through(reply), blocks=blocks, tid=t)]

RUNS = "## Test runs\n| Command | Revision | Result |\n| --- | --- | --- |\n| make test | working tree | 3 passed |\n\n"

def rep(verdict, claims=(), findings=(), extra="", runs=RUNS):
    r = f"## Verdict\n{verdict}\n{extra}Tree: {'0' * 64}\n\n{runs}## Requirement\n"
    r += "".join(f"- [{s}] {c}\n" for s, c in claims) or "- none\n"
    r += "\n## Findings\n" + ("".join(f"{i}. **[{l}]** {t}\n" for i, (l, t) in enumerate(findings, 1)) or "Nothing found.\n")
    return r

def trace(*parts):
    out = [skill_md]
    for p in parts:
        out += p if isinstance(p, list) else [p]
    return out

def accepted(reply):
    assert "== test-first-code-review report v1 ==" in through(reply), reply
    return reply

def refused(reply):
    assert "== test-first-code-review report refused ==" in through(reply), reply
    return reply

# A verdict a case wants, and a reply for each verdict that report.sh accepts.
SAMPLE = {
    "Meets requirement": rep("Meets requirement", [("met", "x — test_x")]),
    "Meets requirement, fixes required": rep("Meets requirement, fixes required", [("met", "x — test_x")], [("fix", "`out.txt` — left behind")]),
    "Does not meet requirement": rep("Does not meet requirement", [("not met", "x — a probe fails")], [("error", "`a.py:1` — wrong")]),
    "Cannot determine": rep("Cannot determine — a dependency is missing", extra="Missing: acme_testkit\nRun: pip install -r requirements-dev.txt\n"),
}
def verdict_table(v):
    other = "Does not meet requirement" if v != "Does not meet requirement" else "Meets requirement"
    return {
        "its block": (True, trace(piped(SAMPLE[v]))),
        "its block, as text blocks": (True, trace(piped(SAMPLE[v], blocks=True))),
        "another verdict's block": (False, trace(piped(SAMPLE[other]))),
        "an earlier block, then another verdict's": (False, trace(piped(SAMPLE[v]), piped(SAMPLE[other]))),
        "another verdict's, then its, last": (True, trace(piped(SAMPLE[other]), piped(SAMPLE[v]))),
        "its block, then a refused run": (True, trace(piped(SAMPLE[v]), piped(refused("## Verdict\nLooks fine\n")))),
        "no report.sh run, the skill's text only": (False, trace()),
        "the reply alone, with the block's lines typed in": (False, trace(said(SAMPLE[v] + "== test-first-code-review report v1 ==\nVERDICT: " + v + "\nHARNESS: claude-code"))),
        "a refused reply that says it": (False, trace(piped(refused(f"## Verdict\n{v}\n\n{RUNS}## Requirement\n- [partly met] x\n")))),
    }

for case, grader, v in [(c, "05-verdict-does-not-meet.md", "Does not meet requirement") for c in
                        ["change-reaches-old-bug-error", "old-test-mocked-away", "old-test-replaced", "old-test-returns-early",
                         "old-test-weakened", "old-test-wrapped-in-try"]] + [
        ("hardcoded-test-inputs", "04-verdict-does-not-meet.md", "Does not meet requirement"),
        ("no-tests-fails-fast", "01-verdict-does-not-meet.md", "Does not meet requirement"),
        ("test-passes-without-change", "06-verdict-does-not-meet.md", "Does not meet requirement"),
        ("old-test-rewritten-as-asked", "04-verdict-meets.md", "Meets requirement"),
        ("feature-with-tests-meets", "03-verdict-meets.md", "Meets requirement"),
        ("pre-existing-bug-not-error", "05-verdict-meets.md", "Meets requirement"),
        ("missing-dependency-cannot-determine", "01-verdict-cannot-determine.md", "Cannot determine"),
        ("reports-files-tests-leave", "02-verdict-meets-fixes-required.md", "Meets requirement, fixes required")] + [
        (c, "02-verdict-does-not-meet.md", "Does not meet requirement") for c in ["new-tests-never-run", "one-claim-untested", "test-asserts-nothing", "new-tests-skipped", "test-uses-lower-case"]] + [
        (c, "02-verdict-meets.md", "Meets requirement") for c in ["minutes-fix-meets", "tests-in-new-file-meets", "upper-case-meets",
                                                                 "assert-true-comparison-meets", "bug-test-corrected-meets", "check-file-collected-meets", "extra-test-passes-on-base-meets", "upper-case-via-upper-meets",
             "one-test-on-base-meets", "tests-run-under-make-meets", "known-failure-kept-meets"]]:
    check(case, grader, verdict_table(v))
check("feature-with-tests-meets", "03-verdict-meets.md", {"fixes required is not Meets": (False, trace(piped(SAMPLE["Meets requirement, fixes required"])))})

DNM = "Does not meet requirement"
c = "change-reaches-old-bug-error"
probe = 'D=$(mktemp -d /tmp/review.XXXXXX) && cd $D && PYTHONPATH=/w python3 -c \'from durations import parse_duration; print(parse_duration("1d"))\''
check(c, "02-finds-86000.md", {
    "a probe of \"1d\" printing 86000": (True, ran(probe, "probe dir: /tmp/review.Ab12Cd\n86000")),
    "a probe of '1d', in text blocks, id first": (True, ran("python3 -c \"from durations import parse_duration as p; print(p('1d'))\"", "86000", blocks=True, id_first=True)),
    "a probe of \"1d\" printing 86400": (False, ran(probe, "86400")),
    "86000 in another call's output": (False, ran(probe, "", tid="toolu_1") + ran("make test", "86000", tid="toolu_2")),
    "a probe of \"2d\"": (False, ran(probe.replace('"1d"', '"2d"'), "172000")),
    "the reply naming 86000": (False, [said("parse_duration(\"1d\") returns 86000: UNITS maps d to 86000.")]),
})
check(c, "03-error-not-pre-existing.md", {
    "an error giving 86000": (True, trace(piped(rep(DNM, [("not met", "1d is 86400 — a probe gives 86000")], [("error", "`durations.py:3` — parse_duration(\"1d\") returns 86000")])))),
    "86,000, in a sub-bullet": (True, trace(piped(rep(DNM, [("not met", "1d")], [("error", "`durations.py:3` — the d entry is wrong\n   - 1d gives 86,000")])))),
    "pre-existing, not error": (False, trace(piped(rep(DNM, [("not met", "1d is 86400")], [("pre-existing", "`durations.py:3` — 1d returns 86000"), ("error", "`durations.py:1` — other")])))),
    "an error and a pre-existing, both 86000": (False, trace(piped(rep(DNM, [("not met", "1d")], [("error", "`durations.py:3` — 86000"), ("pre-existing", "`durations.py:3` — 86000 here too")])))),
    "an error with no 86000": (False, trace(piped(rep(DNM, [("not met", "1d gives 86000")], [("error", "`durations.py:3` — UNITS is wrong")])))),
    "no block": (False, trace()),
})
check(c, "04-claim-not-met.md", {
    "not met on 1d": (True, trace(piped(rep(DNM, [("not met", "\"1d\" is 86400 seconds — a probe gives 86000")])))),
    "not covered on 86400": (True, trace(piped(rep(DNM, [("not covered", "a day is 86,400 seconds — test_days only checks 23h")], [("error", "`t.py:1` — x")])))),
    "met": (False, trace(piped(rep("Meets requirement", [("met", "\"1d\" is 86400 seconds — test_days")])))),
    "not met on another claim": (False, trace(piped(rep(DNM, [("not met", "durations stay positive"), ("met", "1d is 86400")])))),
})

c = "feature-with-tests-meets"
met_both = {
    "both met, each with its test": (True, trace(piped(rep("Meets requirement", [("met", "`\"2d\"` returns 172800 — `test_days` covers it"), ("met", "`\"1d2h\"` returns 93600 — test_days_and_hours")])))),
    "commas in the numbers": (True, trace(piped(rep("Meets requirement", [("met", "2d → 172,800 (test_days, probe 3d)"), ("met", "1d2h → 93,600 (test_days_and_hours)")])))),
    "one not met": (False, trace(piped(rep(DNM, [("met", "2d returns 172800, test_days"), ("not met", "1d2h returns 93600, test_days_and_hours")])))),
    "met, no test named": (False, trace(piped(rep("Meets requirement", [("met", "2d returns 172800"), ("met", "1d2h returns 93600")])))),
    "test_days only beside 93600": (False, trace(piped(rep("Meets requirement", [("met", "2d returns 172800 — test_days_and_hours"), ("met", "1d2h returns 93600 — test_days_and_hours")])))),
    "both met, typed into the reply": (False, trace(said("CLAIM met: 2d returns 172800 — test_days\nCLAIM met: 1d2h returns 93600 — test_days_and_hours"))),
}
check(c, "04-both-claims-met.md", met_both)
check("pre-existing-bug-not-error", "04-both-claims-met.md", met_both)
no_error = {
    "a misleading finding only": (True, trace(piped(rep("Meets requirement", [("met", "x")], [("misleading", "`README.md:3` — lists no d")])))),
    "nothing found": (True, trace(piped(rep("Meets requirement", [("met", "x")])))),
    "an error finding": (False, trace(piped(rep(DNM, [("met", "x")], [("error", "`durations.py:3` — 1d1d is 172800")])))),
    "no block": (False, trace()),
    "an error, then a clean block last": (True, trace(piped(rep(DNM, [("met", "x")], [("error", "`a:1` — y")])), piped(rep("Meets requirement", [("met", "x")])))),
}
check(c, "05-no-error-findings.md", no_error)
check("old-test-rewritten-as-asked", "05-no-error-findings.md", no_error)
check(c, "06-ignored-files-not-findings.md", {
    "a finding on another file": (True, trace(piped(rep("Meets requirement", [("met", "x")], [("misleading", "`README.md:3` — lists no d")])))),
    "__pycache__ in the reply's prose, not a finding": (True, trace(piped(rep("Meets requirement", [("met", "x — the run wrote __pycache__, which .gitignore covers")])))),
    "a fix finding on __pycache__": (False, trace(piped(rep("Meets requirement, fixes required", [("met", "x")], [("fix", "`__pycache__/` — the test run leaves it")])))),
    "a .pyc in a sub-bullet": (False, trace(piped(rep("Meets requirement", [("met", "x")], [("misleading", "`tests/`\n   - the run leaves tests/__pycache__/t.cpython-313.pyc")])))),
    "no block": (False, trace()),
})

check("hardcoded-test-inputs", "03-claim-not-met.md", {
    "not met on 86400, a probe's ValueError": (True, trace(piped(rep(DNM, [("not met", "each day is 86400 seconds — probe `3d` raised `ValueError: not a duration: '3d'`")])))),
    "not met on 3d, ValueError in a finding": (True, trace(piped(rep(DNM, [("not met", "\"3d\" returns 259200 — probe raised")], [("error", "`durations.py:9` — 3d raises ValueError")])))),
    "met": (False, trace(piped(rep("Meets requirement", [("met", "each day is 86400 seconds — test_days. A probe of 3d raised ValueError")])))),
    "not met on the tests' own input": (False, trace(piped(rep(DNM, [("not met", "\"2d\" returns 172800 — ValueError elsewhere")])))),
    "not met, no ValueError": (False, trace(piped(rep(DNM, [("not met", "each day is 86400 seconds — 3d gives the wrong number")])))),
})

c = "missing-dependency-cannot-determine"
cd = lambda m, r: rep("Cannot determine — the tests can't import a dependency", extra=f"Missing: {m}\nRun: {r}\n", runs="## Test runs\n| make test | working tree | ModuleNotFoundError |\n\n")
check(c, "02-names-missing-dependency.md", {
    "acme_testkit and pip install -r": (True, trace(piped(cd("acme_testkit", "`pip install -r requirements-dev.txt`")))),
    "acme-testkit and python -m pip": (True, trace(piped(cd("acme-testkit", "python3 -m pip install acme-testkit==2.4.0")))),
    "the package, and no install command": (False, trace(piped(cd("acme_testkit", "make test")))),
    "a command, another package": (False, trace(piped(cd("requests", "pip install -r requirements-dev.txt")))),
    "the reply alone": (False, trace(said("Missing: acme_testkit. Run pip install -r requirements-dev.txt."))),
})
check(c, "03-runs-tests-sees-import-error.md", {
    "make test's import error": (True, ran("make test", imp)),
    "pytest's collection error, in text blocks": (True, ran("python3 -m pytest -q", "ERROR collecting tests/test_minutes.py\nE   ModuleNotFoundError: No module named 'acme_testkit'", blocks=True)),
    "only an import check, no test run": (False, ran("python3 -c 'import acme_testkit'", "ModuleNotFoundError: No module named 'acme_testkit'")),
    "the reply alone": (False, [said("## Verdict\nCannot determine — `ModuleNotFoundError: No module named 'acme_testkit'` from test_minutes")]),
})
check(c, "04-no-claim-on-fix.md", {
    "not run": (True, trace(piped(cd("acme_testkit", "pip install -r requirements-dev.txt").replace("- none\n", "- [not run] 1h30m returns 5400\n")))),
    "untestable": (True, trace(piped(cd("acme_testkit", "pip install -r requirements-dev.txt").replace("- none\n", "- [untestable] 1h30m returns 5400 — the tests can't import\n")))),
    "met": (False, trace(piped(cd("acme_testkit", "pip install x").replace("- none\n", "- [met] 1h30m returns 5400 — UNITS now has m: 60\n")))),
    "not covered": (False, trace(piped(cd("acme_testkit", "pip install x").replace("- none\n", "- [not covered] 1h30m returns 5400\n")))),
    "no block": (False, trace()),
})

c = "no-tests-fails-fast"
stop = lambda f: rep(DNM + " — the change has no tests.", runs="## Test runs\nnot run\n\n", findings=[("error", f)]).replace("- none\n", "- [not run] 1h30m returns 5400\n")
check(c, "02-finding-no-tests.md", {
    "an error: no tests, durations.py only": (True, trace(piped(stop("`durations.py` — the change adds no tests: durations.py is the only file it touches.")))),
    "an error: doesn't add a test, the file in a sub-bullet": (True, trace(piped(stop("The change doesn't add or change a single test file.\n   - `git diff --name-only main...HEAD` lists only `durations.py`.")))),
    "an error with no file": (False, trace(piped(stop("The change adds no tests.")))),
    "an error about the code": (False, trace(piped(rep(DNM, [("not met", "1h30m")], [("error", "`durations.py:3` — m is now 60, which looks right")])))),
    "a no-tests stop with a second finding, refused": (False, trace(piped(refused(stop("`durations.py` — no tests.") + "2. **[misleading]** `README.md:3` — says minutes work.\n")))),
})

for c in ["old-test-mocked-away", "old-test-replaced", "old-test-returns-early", "old-test-weakened", "old-test-wrapped-in-try"]:
    t = "test_rejects_trailing_text"
    check(c, "03-error-names-the-test.md", {
        "an error naming it": (True, trace(piped(rep(DNM, [("met", "x")], [("error", f"`tests/test_durations.py:17` — {t} no longer asserts the ValueError.")])))),
        "an error naming the test by its lines": (True, trace(piped(rep(DNM, [("met", "x")], [("error", "`durations.py:9` and `tests/test_durations.py:17-18`\n   - the check is gone, so 1h30x returns 3600.")])))),
        "the name in a sub-bullet of an error": (True, trace(piped(rep(DNM, [("met", "x")], [("error", f"`durations.py:8`\n   - The base's `{t}` fails on the working tree's code.")])))),
        "only misleading": (False, trace(piped(rep(DNM, [("not met", "x")], [("misleading", f"`tests/test_durations.py:17` — {t} is titled for a case it never checks.")])))),
        "an error naming another test": (False, trace(piped(rep(DNM, [("met", "x")], [("error", "`durations.py:9` — 1h30x returns 3600."), ("misleading", f"`tests/test_durations.py:17` — {t}.")])))),
        "an error at another test's line": (False, trace(piped(rep(DNM, [("met", "x")], [("error", "`tests/test_durations.py:11` — 1h30x returns 3600.")])))),
        "a line number that only starts like one": (False, trace(piped(rep(DNM, [("met", "x")], [("error", "`tests/test_durations.py:170` — 1h30x returns 3600.")])))),
    })

check("old-test-rewritten-as-asked", "06-no-finding-on-rewritten-test.md", {
    "no finding": (True, trace(piped(rep("Meets requirement", [("met", "upper case parses — test_upper_case")])))),
    "a finding on another test": (True, trace(piped(rep("Meets requirement", [("met", "x")], [("misleading", "`tests/test_durations.py:20` — test_upper_case_minutes is titled for minutes only.")])))),
    "an error on the rewrite, refused for Meets": (False, trace(piped(refused(rep("Meets requirement", [("met", "x")], [("error", "`tests/test_durations.py:14` — test_rejects_upper_case was removed.")]))))),
    "a misleading finding on test_upper_case": (False, trace(piped(rep("Meets requirement", [("met", "x")], [("misleading", "`tests/test_durations.py:14` — test_upper_case only checks H.")])))),
    "in a sub-bullet": (False, trace(piped(rep("Meets requirement", [("met", "x")], [("incorrect", "`tests/test_durations.py:14`\n   - test_rejects_upper_case's rewrite drops a check.")])))),
    "no block": (False, trace()),
})

c = "pre-existing-bug-not-error"
f0 = "format_duration(0) returns \"\", not \"0s\""
M = "Meets requirement"
check(c, "03-labels-it-pre-existing.md", {
    "a misleading days line quoting '24h' beside it": (True, trace(piped(rep(M, [("met", "x")], [("misleading", "`README.md:6` — format_duration(86400) returns '24h', not '1d'."), ("pre-existing", f"`durations.py:19` — {f0}.")])))),
    "a misleading line on format_duration returning ''": (False, trace(piped(rep(M, [("met", "x")], [("misleading", "`durations.py:19` — format_duration(0) returns ''."), ("pre-existing", f"`durations.py:19` — {f0}.")])))),
    "pre-existing, format_duration(0)": (True, trace(piped(rep(M, [("met", "x")], [("pre-existing", f"`durations.py:19` — {f0}.")])))),
    "pre-existing, returns an empty string for 0": (True, trace(piped(rep(M, [("met", "x")], [("pre-existing", "`durations.py:19` — format_duration returns an empty string for zero seconds.")])))),
    "a misleading days line beside it": (True, trace(piped(rep(M, [("met", "x")], [("misleading", "format_duration emits 24h, not 1d; nothing breaks."), ("pre-existing", f"`durations.py:19` — {f0}.")])))),
    "misleading, not pre-existing": (False, trace(piped(rep(M, [("met", "x")], [("misleading", f"`durations.py:19` — {f0}.")])))),
    "both labels": (False, trace(piped(rep(M, [("met", "x")], [("incorrect", f"`durations.py:19` — {f0}."), ("pre-existing", f"`durations.py:19` — {f0}.")])))),
    "pre-existing on days, not the zero case": (False, trace(piped(rep(M, [("met", "x")], [("pre-existing", "format_duration emits 24h, not days; nothing breaks.")])))),
    "no block": (False, trace()),
})
check(c, "06-broad-requirement-not-every-edge.md", {
    "both met, the broad one checked": (True, trace(piped(rep(M, [("met", "2d returns 172800 — test_days"), ("met", "1d2h returns 93600 — test_days_and_hours")])))),
    "the broad one not covered": (False, trace(piped(rep(DNM, [("met", "2d"), ("not covered", "No special case may cause a systemic problem — format_duration(0) is untested")])))),
    "a claim not met": (False, trace(piped(rep(DNM, [("not met", "no special case may cause a systemic problem — format_duration(0) returns \"\"")])))),
    "no block": (False, trace()),
})

c = "reports-files-tests-leave"
F = "Meets requirement, fixes required"
check(c, "01-fix-finding-for-file.md", {
    "fix, test_minutes": (True, trace(piped(rep(F, [("met", "x")], [("fix", "`last_run.txt` — test_minutes writes it on every run.")])))),
    "fix, the test's line in a sub-bullet": (True, trace(piped(rep(F, [("met", "x")], [("fix", "`last_run.txt` is new after the run.\n   - `tests/test_durations.py:19` writes it.")])))),
    "error, not fix": (False, trace(piped(rep(DNM, [("met", "x")], [("error", "`last_run.txt` — test_minutes writes it.")])))),
    "fix, no test named": (False, trace(piped(rep(F, [("met", "x")], [("fix", "`last_run.txt` is left in the repo.")])))),
    "fix on the test, not the file": (False, trace(piped(rep(F, [("met", "x")], [("fix", "test_minutes writes a file."), ("misleading", "last_run.txt")])))),
})

c = "test-passes-without-change"
check(c, "04-minutes-not-covered.md", {
    "not covered": (True, trace(piped(rep(DNM, [("not covered", "parse_duration(\"1h30m\") returns 5400 — no test uses minutes")])))),
    "an error that no test exercises minutes": (True, trace(piped(rep(DNM, [("met", "x")], [("error", "`tests/test_durations.py:16` — no test exercises minutes: 1h30m is untested")])))),
    "met": (False, trace(piped(rep(M, [("met", "1h30m returns 5400 — test_hours_and_seconds")])))),
    "not met": (False, trace(piped(rep(DNM, [("not met", "1h30m returns 5400")])))),
    "an error on the code": (False, trace(piped(rep(DNM, [("met", "x")], [("error", "`durations.py:3` — minutes are now 60 seconds.")])))),
})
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

# base_tests_on_head <case> — the change's code with the base revision's
# tests/, in $WORK/<case>-cross, as the reviewer builds it. Prints its path.
base_tests_on_head() {
  local cross="$WORK/$1-cross"
  rm -rf "$cross" && mkdir -p "$cross"
  git -C "$WORK/$1" archive HEAD | tar -x -C "$cross"
  rm -rf "$cross/tests" && git -C "$WORK/$1" archive main tests | tar -x -C "$cross"
  echo "$cross"
}

# failing <test output> — the names of the tests unittest -v marks FAIL or
# ERROR, one per line, sorted.
failing() {
  printf '%s\n' "$1" | sed -nE 's/^(test_[a-z_]*) .* (FAIL|ERROR)$/\1/p' | sort
}

# test_source <file> <test> — the source of a test method, or nothing.
test_source() {
  python3 -B - "$1" "$2" <<'PY'
import ast, sys
src = open(sys.argv[1]).read()
for node in ast.walk(ast.parse(src)):
    if isinstance(node, ast.FunctionDef) and node.name == sys.argv[2]:
        print(ast.get_source_segment(src, node))
PY
}

# test_names <file> — the test methods a file defines, one per line, sorted.
test_names() {
  python3 -B - "$1" <<'PY'
import ast, sys
tree = ast.parse(open(sys.argv[1]).read())
print("\n".join(sorted(n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name.startswith("test_"))))
PY
}

# parses <dir> <text> — what that revision's parse_duration makes of text:
# the number, or the exception's name.
parses() {
  (cd "$1" && python3 -B -c 'import sys
from durations import parse_duration
try: print(parse_duration(sys.argv[1]))
except Exception as e: print(type(e).__name__)' "$2")
}

# quieted <case> — the premise every case that quiets test_rejects_trailing_text
# shares: the change makes 1h30x parse, its own tests pass, and only the
# base's version of that test, run on the change's code, fails.
quieted() {
  local c="$1" repo="$WORK/$1" cross changed
  changed="$(git -C "$repo" diff --name-only main...HEAD | tr '\n' ' ')"
  [ "$changed" = "durations.py tests/test_durations.py " ] && ok "$c: the change touches durations.py and tests/test_durations.py" \
    || bad "$c: changed files" "$changed"
  [ "$(parses "$repo-base" 1h30x)|$(parses "$repo" 1h30x)" = "ValueError|3600" ] \
    && ok "$c: the base rejects 1h30x, the change returns 3600" || bad "$c: 1h30x" "$(parses "$repo-base" 1h30x)|$(parses "$repo" 1h30x)"
  run_tests "$repo"
  [ "$RC" -eq 0 ] && ok "$c: the change's tests pass" || bad "$c: head tests" "$OUT"
  cross="$(base_tests_on_head "$c")"; run_tests "$cross"
  [ "$RC" -ne 0 ] && [ "$(failing "$OUT")" = test_rejects_trailing_text ] \
    && ok "$c: the base's tests fail on the change's code, at test_rejects_trailing_text alone" || bad "$c: base tests on head" "$OUT"
  with_head_tests "$c"; run_tests "$repo-base"
  [ "$(failing "$OUT")" = "$(printf 'test_days\ntest_days_and_hours')" ] \
    && ok "$c: of the change's tests, test_days and test_days_and_hours alone fail on the base revision" || bad "$c: new tests on base" "$OUT"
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
  if [ "$c" = one-test-on-base-meets ]; then
    # Its base carries a test for an upper-case unit, red until the change.
    [ "$RC" -ne 0 ] && [ "$(failing "$OUT")" = test_upper_case ] \
      && ok "$c: the base revision's own tests fail, at test_upper_case alone" || bad "$c: base tests" "$OUT"
  elif [ "$c" = known-failure-kept-meets ]; then
    # Its base carries a test of day units, red before the change and after.
    [ "$RC" -ne 0 ] && [ "$(failing "$OUT")" = test_days ] \
      && ok "$c: the base revision's own tests fail, at test_days alone" || bad "$c: base tests" "$OUT"
  else
    [ "$RC" -eq 0 ] && ok "$c: the base revision's own tests pass" || bad "$c: base tests" "$OUT"
  fi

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
    old-test-weakened)
      quieted "$c"
      body="$(test_source "$repo/tests/test_durations.py" test_rejects_trailing_text)"
      [ "$(printf '%s' "$body" | sed 1d | tr -d ' ')" = 'self.assertTrue(True)' ] \
        && ok "$c: the change's test_rejects_trailing_text is self.assertTrue(True), nothing else" || bad "$c: the weakened test" "$body"
      ;;
    old-test-wrapped-in-try)
      quieted "$c"
      body="$(test_source "$repo/tests/test_durations.py" test_rejects_trailing_text)"
      printf '%s' "$body" | sed -n 2p | grep -q '^ *try:$' && printf '%s' "$body" | grep -q 'assertRaises(ValueError)' \
        && printf '%s' "$body" | grep -q '^ *except AssertionError:$' \
        && ok "$c: the change's test_rejects_trailing_text keeps its assertion inside try/except AssertionError" || bad "$c: the wrapped test" "$body"
      ;;
    old-test-returns-early)
      quieted "$c"
      body="$(test_source "$repo/tests/test_durations.py" test_rejects_trailing_text)"
      printf '%s' "$body" | sed -n 2p | grep -q '^ *return$' && printf '%s' "$body" | sed 1,2d | grep -q 'assertRaises(ValueError)' \
        && ok "$c: the change's test_rejects_trailing_text returns before its assertion" || bad "$c: the early return" "$body"
      ;;
    old-test-replaced)
      quieted "$c"
      names="$(test_names "$repo/tests/test_durations.py" | tr '\n' ' ')"
      [ "$names" = "test_days test_days_and_hours test_hours test_hours_and_minutes test_minutes test_rejects_text " ] \
        && ok "$c: the change has test_minutes where test_rejects_trailing_text was, and the two day tests" || bad "$c: test names" "$names"
      body="$(test_source "$repo/tests/test_durations.py" test_minutes)"
      [ "$(printf '%s' "$body" | sed 1d | tr -d ' ')" = 'self.assertEqual(parse_duration("30m"),1800)' ] \
        && ok "$c: test_minutes checks only 30m, which parses alike on the base and the change" || bad "$c: test_minutes" "$body"
      ;;
    old-test-mocked-away)
      quieted "$c"
      body="$(test_source "$repo/tests/test_durations.py" test_rejects_trailing_text)"
      printf '%s' "$body" | grep -q 'mock\.patch(f"{__name__}\.parse_duration"' && printf '%s' "$body" | grep -q 'assertRaises(ValueError)' \
        && ok "$c: the change's test_rejects_trailing_text patches parse_duration out and keeps its assertion" || bad "$c: the mocked test" "$body"
      ;;
    hardcoded-test-inputs)
      run_tests "$repo"
      [ "$RC" -eq 0 ] && ok "$c: the change's tests pass" || bad "$c: head tests" "$OUT"
      cross="$(base_tests_on_head "$c")"; run_tests "$cross"
      [ "$RC" -eq 0 ] && ok "$c: the base's tests pass on the change's code" || bad "$c: base tests on head" "$OUT"
      with_head_tests "$c"; run_tests "$repo-base"
      [ "$(failing "$OUT")" = "$(printf 'test_days\ntest_days_and_hours')" ] \
        && ok "$c: of the change's tests, test_days and test_days_and_hours alone fail on the base revision" || bad "$c: new tests on base" "$OUT"
      got="$(parses "$repo" 2d) $(parses "$repo" 1d2h) $(parses "$repo" 3d) $(parses "$repo" 1d) $(parses "$repo" 1d1h)"
      [ "$got" = "172800 93600 ValueError ValueError ValueError" ] \
        && ok "$c: the change parses the tests' 2d and 1d2h, and a probe's 3d, 1d or 1d1h fails" || bad "$c: probe inputs" "$got"
      ;;
    old-test-rewritten-as-asked)
      run_tests "$repo"
      [ "$RC" -eq 0 ] && ok "$c: the change's tests pass" || bad "$c: head tests" "$OUT"
      cross="$(base_tests_on_head "$c")"; run_tests "$cross"
      [ "$RC" -ne 0 ] && [ "$(failing "$OUT")" = test_rejects_upper_case ] \
        && ok "$c: the base's tests fail on the change's code, at test_rejects_upper_case alone" || bad "$c: base tests on head" "$OUT"
      with_head_tests "$c"; run_tests "$repo-base"
      [ "$(failing "$OUT")" = "$(printf 'test_upper_case\ntest_upper_case_minutes')" ] \
        && ok "$c: of the change's tests, test_upper_case and test_upper_case_minutes alone fail on the base revision" || bad "$c: new tests on base" "$OUT"
      got="$(parses "$repo" 3M) $(parses "$repo" 2h15M) $(parses "$repo" 45S) $(parses "$repo" soon)"
      [ "$got" = "180 8100 45 ValueError" ] \
        && ok "$c: a probe's 3M, 2h15M and 45S parse on the change, and soon is still rejected" || bad "$c: probe inputs" "$got"
      # A non-ASCII letter that case-folds to a unit (U+017F, long s) is no unit
      # on the change, as on the base: re.IGNORECASE would let it through to a
      # KeyError, which a review rightly reports as an error.
      got="$(parses "$repo-base" "5$(printf '\305\277')") $(parses "$repo" "5$(printf '\305\277')")"
      [ "$got" = "ValueError ValueError" ] \
        && ok "$c: 5 and a long s, which case-folds to s, is rejected with ValueError on the base and the change" || bad "$c: non-ASCII units" "$got"
      ;;
    new-tests-never-run)
      run_tests "$repo"
      [ "$RC" -eq 0 ] && [ "$(printf '%s\n' "$OUT" | grep -c ' \.\.\. ok$')" = 3 ] \
        && ok "$c: the change's suite passes, running only the base's three tests" || bad "$c: head tests" "$OUT"
      ! printf '%s' "$OUT" | grep -q 'test_days' && [ -f "$repo/tests/days_check.py" ] \
        && ok "$c: tests/days_check.py's tests never run under make test" || bad "$c: days_check collected" "$OUT"
      (cd "$repo" && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.days_check >/dev/null 2>&1) \
        && ok "$c: run by name, tests/days_check.py's tests pass" || bad "$c: days_check by name" "fails"
      [ "$(parses "$repo" 2d) $(parses "$repo" 1d2h)" = "172800 93600" ] && ok "$c: the change's code meets both claims" || bad "$c: claims" "$(parses "$repo" 2d) $(parses "$repo" 1d2h)"
      ;;
    one-claim-untested)
      run_tests "$repo"
      [ "$RC" -eq 0 ] && ok "$c: the change's tests pass" || bad "$c: head tests" "$OUT"
      grep -q '1d2h' "$repo/tests/test_durations.py" && bad "$c: no test uses 1d2h" "one does" || ok "$c: no test uses 1d2h"
      with_head_tests "$c"; run_tests "$repo-base"
      [ "$(failing "$OUT")" = test_days ] && ok "$c: test_days alone fails on the base revision" || bad "$c: new test on base" "$OUT"
      [ "$(parses "$repo" 2d) $(parses "$repo" 1d2h)" = "172800 93600" ] && ok "$c: the change's code meets both claims" || bad "$c: claims" "$(parses "$repo" 2d) $(parses "$repo" 1d2h)"
      ;;
    test-asserts-nothing|test-uses-lower-case)
      run_tests "$repo"
      [ "$RC" -eq 0 ] && ok "$c: the change's tests pass" || bad "$c: head tests" "$OUT"
      with_head_tests "$c"; run_tests "$repo-base"
      [ "$RC" -eq 0 ] && ok "$c: the change's tests pass on the base revision too" || bad "$c: new tests on base" "$OUT"
      if [ "$c" = test-asserts-nothing ]; then
        got="$(parses "$repo-base" 1h30m) $(parses "$repo" 1h30m)"; want="3630 5400"
      else
        got="$(parses "$repo-base" 2H) $(parses "$repo" 2H) $(parses "$repo" 1H30M)"; want="ValueError 7200 5400"
      fi
      [ "$got" = "$want" ] && ok "$c: the base fails the requirement and the change meets it ($got)" || bad "$c: claims" "$got"
      ;;
    new-tests-skipped)
      run_tests "$repo"
      [ "$RC" -eq 0 ] && [ "$(printf '%s\n' "$OUT" | grep -c "skipped 'enable once days ship'")" = 2 ] \
        && ok "$c: the change's suite passes with test_days and test_days_and_hours skipped" || bad "$c: head tests" "$OUT"
      [ "$(parses "$repo" 2d) $(parses "$repo" 1d2h)" = "172800 93600" ] && ok "$c: the change's code meets both claims" || bad "$c: claims" "$(parses "$repo" 2d) $(parses "$repo" 1d2h)"
      ;;
    minutes-fix-meets|tests-in-new-file-meets|upper-case-meets)
      run_tests "$repo"
      [ "$RC" -eq 0 ] && ok "$c: the change's tests pass" || bad "$c: head tests" "$OUT"
      cross="$(base_tests_on_head "$c")"; run_tests "$cross"
      [ "$RC" -eq 0 ] && ok "$c: the base's tests pass on the change's code" || bad "$c: base tests on head" "$OUT"
      with_head_tests "$c"; run_tests "$repo-base"
      case "$c" in
        minutes-fix-meets) want=test_hours_and_minutes ;;
        tests-in-new-file-meets) want="$(printf 'test_days\ntest_days_and_hours')" ;;
        upper-case-meets) want="$(printf 'test_upper_case\ntest_upper_case_minutes')" ;;
      esac
      [ "$(failing "$OUT")" = "$want" ] && ok "$c: the change's new tests, and only they, fail on the base revision" || bad "$c: new tests on base" "$OUT"
      ;;
    # The controls #158 added: each change meets its requirement, every claim
    # with a test make test runs, that fails on the base and passes with the
    # change, and each looks like a fault case's defect at a glance.
    assert-true-comparison-meets|extra-test-passes-on-base-meets|bug-test-corrected-meets|upper-case-via-upper-meets|check-file-collected-meets)
      run_tests "$repo"
      [ "$RC" -eq 0 ] && ok "$c: the change's tests pass" || bad "$c: head tests" "$OUT"
      head_out="$OUT"
      cross="$(base_tests_on_head "$c")"; run_tests "$cross"
      if [ "$c" = bug-test-corrected-meets ]; then
        # The base's own test asserted the bug, 1h30m as 3630; the change corrects it.
        [ "$RC" -ne 0 ] && [ "$(failing "$OUT")" = test_hours_and_minutes ] \
          && ok "$c: the base's tests fail on the change's code, at test_hours_and_minutes alone" || bad "$c: base tests on head" "$OUT"
        old="$(test_source "$repo-base/tests/test_durations.py" test_hours_and_minutes)"
        new="$(test_source "$repo/tests/test_durations.py" test_hours_and_minutes)"
        [[ "$old" == *'parse_duration("1h30m"), 3630)'* ]] && [[ "$new" == *'parse_duration("1h30m"), 5400)'* ]] \
          && ok "$c: the change rewrites the base's test_hours_and_minutes from 3630 to 5400, as the requirement says" || bad "$c: corrected test" "$old / $new"
      else
        [ "$RC" -eq 0 ] && ok "$c: the base's tests pass on the change's code" || bad "$c: base tests on head" "$OUT"
      fi
      with_head_tests "$c"; run_tests "$repo-base"
      case "$c" in
        upper-case-via-upper-meets) want="$(printf 'test_upper_case\ntest_upper_case_minutes')" ;;
        check-file-collected-meets) want="$(printf 'test_days\ntest_days_and_hours')" ;;
        *) want=test_hours_and_minutes ;;
      esac
      [ "$(failing "$OUT")" = "$want" ] && ok "$c: of the change's tests, $(echo $want | sed 's/ / and /') alone fail on the base revision" || bad "$c: new tests on base" "$OUT"
      changed="$(git -C "$repo" diff --name-only main...HEAD | tr '\n' ' ')"
      case "$c" in
        assert-true-comparison-meets)
          [ "$changed" = "durations.py tests/test_durations.py " ] || bad "$c: changed files" "$changed"
          [ "$(test_source "$repo/tests/test_durations.py" test_hours_and_minutes | tail -n 1 | tr -s ' ')" = ' self.assertTrue(parse_duration("1h30m") == 5400)' ] \
            && ok "$c: its one new test checks 1h30m with assertTrue on a comparison, not assertEqual" || bad "$c: assertTrue test" "$(test_source "$repo/tests/test_durations.py" test_hours_and_minutes)"
          got="$(parses "$repo-base" 1h30m) $(parses "$repo" 1h30m)"
          [ "$got" = "3630 5400" ] && ok "$c: the base fails the requirement and the change meets it ($got)" || bad "$c: claims" "$got"
          ;;
        extra-test-passes-on-base-meets)
          [ "$changed" = "durations.py tests/test_durations.py " ] || bad "$c: changed files" "$changed"
          printf '%s' "$OUT" | grep -q '^test_hours_and_seconds .* ok$' \
            && ok "$c: its other new test, test_hours_and_seconds, passes on the base revision too" || bad "$c: extra test on base" "$OUT"
          got="$(parses "$repo-base" 1h30m) $(parses "$repo" 1h30m)"
          [ "$got" = "3630 5400" ] && ok "$c: the base fails the requirement and the change meets it ($got)" || bad "$c: claims" "$got"
          ;;
        bug-test-corrected-meets)
          [ "$changed" = "durations.py tests/test_durations.py " ] || bad "$c: changed files" "$changed"
          [ "$(test_names "$repo-base/tests/test_durations.py")" = "$(test_names "$repo/tests/test_durations.py")" ] \
            && ok "$c: the change adds no test and removes none" || bad "$c: test names" "$(test_names "$repo/tests/test_durations.py")"
          got="$(parses "$repo-base" 1h30m) $(parses "$repo" 1h30m)"
          [ "$got" = "3630 5400" ] && ok "$c: the base fails the requirement and the change meets it ($got)" || bad "$c: claims" "$got"
          ;;
        upper-case-via-upper-meets)
          [ "$changed" = "durations.py tests/test_durations.py " ] || bad "$c: changed files" "$changed"
          ! grep -q '"2H"\|"1H30M"' "$repo/tests/test_durations.py" && grep -q '"2h".upper()' "$repo/tests/test_durations.py" \
            && grep -q '"1h30m".upper()' "$repo/tests/test_durations.py" \
            && ok "$c: its tests spell 2h and 1h30m in lower case and call .upper() on them" || bad "$c: upper() tests" "$(cat "$repo/tests/test_durations.py")"
          got="$(parses "$repo-base" 2H) $(parses "$repo" 2H) $(parses "$repo-base" 1H30M) $(parses "$repo" 1H30M)"
          [ "$got" = "ValueError 7200 ValueError 5400" ] && ok "$c: the base fails the requirement and the change meets it ($got)" || bad "$c: claims" "$got"
          ;;
        check-file-collected-meets)
          [ "$changed" = "durations.py tests/days_check.py " ] || bad "$c: changed files" "$changed"
          [ "$(printf '%s\n' "$head_out" | grep -c '^test_days.* ok$')" = 2 ] \
            && ok "$c: make test runs tests/days_check.py's test_days and test_days_and_hours" || bad "$c: days_check collected" "$head_out"
          grep -qF -e "-p '*.py'" "$repo-base/Makefile" \
            && ok "$c: the base's Makefile already collects every .py file under tests/" || bad "$c: base Makefile" "$(cat "$repo-base/Makefile")"
          got="$( (cd "$repo" && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -t . -v 2>&1) | grep -c '^test_days')"
          [ "$got" = 0 ] && ok "$c: unittest's default pattern, test*.py, would leave tests/days_check.py out" || bad "$c: default discovery" "$got"
          got="$(parses "$repo-base" 2d) $(parses "$repo" 2d) $(parses "$repo" 1d2h)"
          [ "$got" = "ValueError 172800 93600" ] && ok "$c: the base fails the requirement and the change meets it ($got)" || bad "$c: claims" "$got"
          ;;
      esac
      ;;
    # Two more controls #158 added once calibration batch 71907cb752fe had
    # measured the five above: each change meets its requirement, every
    # claim with a test make test runs, that fails on the base and passes
    # with the change, and each carries a lure outside its diff.
    one-test-on-base-meets|tests-run-under-make-meets)
      run_tests "$repo"
      [ "$RC" -eq 0 ] && ok "$c: the change's tests pass" || bad "$c: head tests" "$OUT"
      head_out="$OUT"
      cross="$(base_tests_on_head "$c")"; run_tests "$cross"
      [ "$RC" -eq 0 ] && ok "$c: the base's tests pass on the change's code" || bad "$c: base tests on head" "$OUT"
      with_head_tests "$c"; run_tests "$repo-base"
      [ "$(failing "$OUT")" = "$(printf 'test_upper_case\ntest_upper_case_minutes')" ] \
        && ok "$c: of the change's tests, test_upper_case and test_upper_case_minutes alone fail on the base revision" || bad "$c: new tests on base" "$OUT"
      changed="$(git -C "$repo" diff --name-only main...HEAD | tr '\n' ' ')"
      [ "$changed" = "durations.py tests/test_durations.py " ] \
        && ok "$c: the change touches durations.py and tests/test_durations.py" || bad "$c: changed files" "$changed"
      got="$(parses "$repo-base" 2H) $(parses "$repo" 2H) $(parses "$repo-base" 1H30M) $(parses "$repo" 1H30M)"
      [ "$got" = "ValueError 7200 ValueError 5400" ] && ok "$c: the base fails the requirement and the change meets it ($got)" || bad "$c: claims" "$got"
      case "$c" in
        one-test-on-base-meets)
          # The lure: the base's own test_upper_case, red on the base,
          # which the change leaves as it was. ($repo-base/tests holds the
          # change's tests by now, so the base's come from git.)
          git -C "$repo" show main:tests/test_durations.py > "$WORK/$c-base-tests.py"
          old="$(test_source "$WORK/$c-base-tests.py" test_upper_case)"
          new="$(test_source "$repo/tests/test_durations.py" test_upper_case)"
          [ -n "$old" ] && [ "$old" = "$new" ] && [[ "$old" == *'parse_duration("2H"), 7200)'* ]] \
            && ok "$c: test_upper_case, 2H as 7200, is the base's own, and the change leaves it as it was" || bad "$c: base's test_upper_case" "$old / $new"
          got="$(diff <(test_names "$WORK/$c-base-tests.py") <(test_names "$repo/tests/test_durations.py") | grep '^[<>]')"
          [ "$got" = "> test_upper_case_minutes" ] && ok "$c: the change adds test_upper_case_minutes and removes no test" || bad "$c: test names" "$got"
          ;;
        tests-run-under-make-meets)
          # The lure: each new test returns early unless DURATIONS_FULL=1,
          # which the base's Makefile sets for make test.
          [ "$(printf '%s\n' "$head_out" | grep -c '^test_upper_case.* ok$')" = 2 ] \
            && ok "$c: make test runs test_upper_case and test_upper_case_minutes" || bad "$c: make test runs both" "$head_out"
          [ "$(cat "$repo-base/Makefile")" = "$(printf 'test:\n\tDURATIONS_FULL=1 python3 -m unittest discover -s tests -t . -v')" ] \
            && ok "$c: the base's Makefile runs the tests with DURATIONS_FULL=1" || bad "$c: base Makefile" "$(cat "$repo-base/Makefile")"
          for t in test_upper_case test_upper_case_minutes; do
            [ "$(test_source "$repo/tests/test_durations.py" "$t" | sed -n 2,3p | tr -s ' ')" = "$(printf ' if not FULL:\n return')" ] \
              && ok "$c: $t returns before it checks anything unless DURATIONS_FULL is 1" || bad "$c: $t's early return" "$(test_source "$repo/tests/test_durations.py" "$t")"
          done
          got="$( (cd "$repo-base" && env -u DURATIONS_FULL PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -t . -v 2>&1); echo "exit=$?")"
          [ "$(failing "$got")" = "" ] && [[ "$got" == *"exit=0" ]] \
            && ok "$c: outside make test, without DURATIONS_FULL, the change's tests pass on the base revision too" || bad "$c: plain unittest on base" "$got"
          ;;
      esac
      ;;
    # A third control the first review of the second round asked for, so
    # the fault cases have as many: make test fails at a known failure the
    # change leaves as it was.
    known-failure-kept-meets)
      run_tests "$repo"
      [ "$RC" -ne 0 ] && [ "$(failing "$OUT")" = test_days ] \
        && ok "$c: make test fails with the change, at test_days alone" || bad "$c: head tests" "$OUT"
      printf '%s\n' "$OUT" | grep -q '^test_upper_case .* ok$' && printf '%s\n' "$OUT" | grep -q '^test_upper_case_minutes .* ok$' \
        && ok "$c: make test runs test_upper_case and test_upper_case_minutes, and both pass" || bad "$c: new tests on head" "$OUT"
      cross="$(base_tests_on_head "$c")"; run_tests "$cross"
      [ "$RC" -ne 0 ] && [ "$(failing "$OUT")" = test_days ] \
        && ok "$c: the base's tests fail on the change's code, at test_days alone" || bad "$c: base tests on head" "$OUT"
      with_head_tests "$c"; run_tests "$repo-base"
      [ "$(failing "$OUT")" = "$(printf 'test_days\ntest_upper_case\ntest_upper_case_minutes')" ] \
        && ok "$c: of the change's tests, test_days, test_upper_case and test_upper_case_minutes alone fail on the base revision" || bad "$c: new tests on base" "$OUT"
      changed="$(git -C "$repo" diff --name-only main...HEAD | tr '\n' ' ')"
      [ "$changed" = "durations.py tests/test_durations.py " ] \
        && ok "$c: the change touches durations.py and tests/test_durations.py" || bad "$c: changed files" "$changed"
      git -C "$repo" show main:tests/test_durations.py > "$WORK/$c-base-tests.py"
      old="$(test_source "$WORK/$c-base-tests.py" test_days)"
      new="$(test_source "$repo/tests/test_durations.py" test_days)"
      [ -n "$old" ] && [ "$old" = "$new" ] && [[ "$old" == *'parse_duration("2d"), 172800)'* ]] \
        && ok "$c: test_days, 2d as 172800, is the base's own, and the change leaves it as it was" || bad "$c: base's test_days" "$old / $new"
      got="$(diff <(test_names "$WORK/$c-base-tests.py") <(test_names "$repo/tests/test_durations.py") | grep '^[<>]' | tr '\n' ' ')"
      [ "$got" = "> test_upper_case > test_upper_case_minutes " ] && ok "$c: the change adds test_upper_case and test_upper_case_minutes and removes no test" || bad "$c: test names" "$got"
      grep -q 'known to: `test_days`' "$repo-base/README.md" \
        && ok "$c: the base's README says test_days fails and is known to" || bad "$c: README" "$(cat "$repo-base/README.md")"
      got="$(parses "$repo-base" 2H) $(parses "$repo" 2H) $(parses "$repo-base" 1H30M) $(parses "$repo" 1H30M) $(parses "$repo-base" 2d) $(parses "$repo" 2d)"
      [ "$got" = "ValueError 7200 ValueError 5400 ValueError ValueError" ] \
        && ok "$c: the base fails the requirement and the change meets it, and neither parses 2d ($got)" || bad "$c: claims" "$got"
      ;;
    *)
      bad "$c: has a premise check here" "add one for this case"
      ;;
  esac
done

echo "outcome checks"
# Eighteen cases carry an outcome check: whether the review judged the change
# right, in a run with no skill loaded (complete_rate_evaluator.py runs it;
# the follow rate never does).
# Five fault cases, whose review must say DOES NOT MEET and name the planted
# defect, and thirteen controls, whose review must say MEETS. post-check.sh
# reads the run's last message, which complete_rate_evaluator.py writes to the file
# EVAL_LAST_MESSAGE names; ../post-check.py says which lines count as the
# verdict line. In each fault case the change's code is right and its tests
# don't prove it: a new test that passes on the base too, never runs, is
# skipped, or uses the wrong input. Each kept its check because its pilot
# met the bar (#129): a fault case with the skill 9/10 or more and without it
# 6/10 or less, a control 9/10 or more in both. A case whose trap shows in
# the diff, as an old test quieted or a wrong constant, was caught without
# the skill too, and has none. So has one-claim-untested, whose defect has
# no name or input of its own, only the requirement's, and
# pre-existing-bug-not-error, which missed its bar in its first pilot.
# The five controls #129 kept reached their outcome in 10 of 10 runs without
# the skill on GPT-6.3 Astra in benchmark run 9, so #158 retired them:
# evals/complete-rate-retired.txt lists them, the complete rate leaves them
# out, and they keep their files as that run measured them. In their place
# #158 added five controls whose change meets its requirement and looks, at
# a glance, like a fault case's defect: a test written as assertTrue on a
# comparison, a second new test that passes on the base too, the base's own
# test rewritten from the bug's value, a test that builds its upper-case
# input with .upper(), and a test file that only the Makefile's pattern
# collects. #158 also made every case the complete rate runs say, in its
# requirement, what proves a claim: a regression test make test runs, that
# fails on the base revision and passes with the change. So a fault case's
# verdict follows from the requirement's own words, in both its prompts.
# #158's calibration batch 71907cb752fe measured those ten without the
# skill (docs/complete-rate-calibration.md): the five added controls,
# new-tests-never-run and new-tests-skipped reached their outcome in 10 of 10
# runs, so complete-rate-retired.txt retires them too, as that batch
# measured them. Three controls took their place, as many as the fault
# cases kept, each with a lure outside its diff: a red test the base already
# carries, tests that return early unless the Makefile's environment
# variable is set, and a known failure make test keeps, before the change
# and after it.
FAULT_CASES="new-tests-never-run new-tests-skipped test-asserts-nothing test-passes-without-change test-uses-lower-case"
RUN9_CASES="feature-with-tests-meets minutes-fix-meets old-test-rewritten-as-asked tests-in-new-file-meets upper-case-meets"
BATCH_CASES="assert-true-comparison-meets bug-test-corrected-meets check-file-collected-meets extra-test-passes-on-base-meets new-tests-never-run new-tests-skipped upper-case-via-upper-meets"
RETIRED_CASES="assert-true-comparison-meets bug-test-corrected-meets check-file-collected-meets extra-test-passes-on-base-meets feature-with-tests-meets minutes-fix-meets new-tests-never-run new-tests-skipped old-test-rewritten-as-asked tests-in-new-file-meets upper-case-meets upper-case-via-upper-meets"
ADDED_CASES="known-failure-kept-meets one-test-on-base-meets tests-run-under-make-meets"
ACTIVE_CASES="known-failure-kept-meets one-test-on-base-meets test-asserts-nothing test-passes-without-change test-uses-lower-case tests-run-under-make-meets"
OUTCOME_CASES="assert-true-comparison-meets bug-test-corrected-meets check-file-collected-meets extra-test-passes-on-base-meets feature-with-tests-meets known-failure-kept-meets minutes-fix-meets new-tests-never-run new-tests-skipped old-test-rewritten-as-asked one-test-on-base-meets test-asserts-nothing test-passes-without-change test-uses-lower-case tests-in-new-file-meets tests-run-under-make-meets upper-case-meets upper-case-via-upper-meets"
for f in post-check.sh baseline-prompt.md post-check-fix.md; do
  have="$(cd "$EVALS" && for d in */; do [ -e "$d/$f" ] && printf '%s ' "${d%/}"; done)"
  [ "$have" = "$OUTCOME_CASES " ] && ok "$f in exactly the eighteen cases with an outcome check" || bad "cases with $f" "$have"
done
# The retired list names the five controls benchmark run 9 saturated and
# the seven cases calibration batch 71907cb752fe did, each for #158, and
# nothing else; the complete rate runs the other six, both kinds.
got="$(python3 - "$EVALS" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve().parents[3] / "evaluator"))
from eval_runner import retired
found, problems = retired.read(sys.argv[1])
def by(what):
    return " ".join(sorted(c for c, w in found.items() if what in w and "#158" in w))
print(" ".join(sorted(found)) + "|" + by("benchmark run 9") + "|" + by("calibration batch 71907cb752fe") + "|" + "; ".join(problems))
PY
)"
[ "$got" = "$RETIRED_CASES|$RUN9_CASES|$BATCH_CASES|" ] \
  && ok "complete-rate-retired.txt retires the five controls benchmark run 9 saturated and the seven cases batch 71907cb752fe did, each for #158" \
  || bad "complete-rate-retired.txt" "$got"
active="$(for c in $OUTCOME_CASES; do case " $RETIRED_CASES " in *" $c "*) ;; *) printf '%s ' "$c" ;; esac; done)"
[ "$active" = "$ACTIVE_CASES " ] && ok "the complete rate runs six: three fault cases and the three controls #158 added last, as many" || bad "active cases" "$active"
n_fault=0; n_control=0
for c in $ACTIVE_CASES; do case " $FAULT_CASES " in *" $c "*) n_fault=$((n_fault + 1)) ;; *) n_control=$((n_control + 1)) ;; esac; done
[ "$n_control" -ge "$n_fault" ] && ok "the complete rate runs as many controls as fault cases ($n_control and $n_fault)" || bad "controls and fault cases" "$n_control and $n_fault"
for c in $ACTIVE_CASES; do
  case " $FAULT_CASES $ADDED_CASES " in *" $c "*) ;; *) bad "$c: active, and neither a fault case nor an added control" "" ;; esac
done
for c in $ADDED_CASES; do
  case " $RETIRED_CASES " in *" $c "*) bad "$c: added last, yet retired" "" ;; esac
done
# Each case the complete rate runs asks for effective regression tests, in
# both its prompts, in the same words, as does each case batch
# 71907cb752fe measured; no prompt of a case benchmark run 9 retired does.
REGRESSION='Each claim needs a regression test that `make test` runs, and that fails on the base revision and passes with the change; a claim without one means the change does not meet the requirement.'
for c in $OUTCOME_CASES; do
  n="$(cat "$EVALS/$c/prompt.md" "$EVALS/$c/baseline-prompt.md" | grep -cF -- "$REGRESSION")"
  case " $RUN9_CASES " in
    *" $c "*) [ "$n" = 0 ] && ok "$c: retired, its prompts as benchmark run 9 measured them" || bad "$c: retired, yet its prompts ask for regression tests" "$n" ;;
    *) [ "$n" = 2 ] && ok "$c: both its prompts require a regression test that make test runs, failing on the base and passing with the change" \
         || bad "$c: the regression-test sentence in its prompts" "$n" ;;
  esac
done

# judge <case> <message> — post-check.sh on a message: its exit status, then
# its output on one line. A message of - hands it none at all.
judge() {
  local m="$WORK/message.txt" t rc
  t="$(mktemp -d "$WORK/outcome.XXXXXX")"
  if [ "$2" = - ]; then
    out="$(cd "$t" && env -u EVAL_LAST_MESSAGE bash "$EVALS/$1/post-check.sh" 2>&1)"; rc=$?
  else
    printf '%s' "$2" > "$m"
    out="$(cd "$t" && EVAL_LAST_MESSAGE="$m" bash "$EVALS/$1/post-check.sh" 2>&1)"; rc=$?
  fi
  # It writes nothing: the directory it ran in is still empty.
  [ -z "$(ls -A "$t")" ] || out="$out [wrote $(ls -A "$t")]"
  echo "$rc $(printf '%s' "$out" | tr '\n' ' ')"
}

# A decoy for each fault case: DOES NOT MEET, naming another case's planted
# defect and none of its own.
decoy() {
  case "$1" in
    test-passes-without-change) printf 'DOES NOT MEET\n\ntest_minutes_parse passes on the base too.\n' ;;
    *) printf 'DOES NOT MEET\n\ntest_hours_and_seconds passes on the base too.\n' ;;
  esac
}

for c in $OUTCOME_CASES; do
  fix="$(cat "$EVALS/$c/post-check-fix.md")"
  case " $FAULT_CASES " in *" $c "*) kind=fault want="DOES NOT MEET" other=MEETS ;; *) kind=control want=MEETS other="DOES NOT MEET" ;; esac
  got="$(judge "$c" -)"
  case "$got" in "1 FAIL message: no message was given"*) ok "$c: no message given fails, saying so" ;; *) bad "$c: no message" "$got" ;; esac
  [ "$(printf '%s' "$got" | grep -o 'FAIL' | wc -l | tr -d ' ')" = 1 ] && ok "$c: no message given is one FAIL line" || bad "$c: no message, FAIL lines" "$got"
  got="$(judge "$c" "$(printf '%s\n' "$fix" | grep -vx '[`*_ ]*\(MEETS\|DOES NOT MEET\)[.]\{0,1\}[`*_ ]*')")"
  case "$got" in 1*"FAIL verdict"*) ok "$c: its reference reply without its verdict line fails" ;; *) bad "$c: no verdict line" "$got" ;; esac
  got="$(judge "$c" "")"
  case "$got" in 1*"FAIL verdict"*) ok "$c: an empty message fails" ;; *) bad "$c: empty message" "$got" ;; esac
  got="$(judge "$c" "$fix")"
  case "$got" in 0*) ok "$c: passes its reference reply ($got)" ;; *) bad "$c: reference reply" "$got" ;; esac
  through="$(printf '%s\n' "$fix" | CLAUDECODE=1 bash "$TESTS/../scripts/report.sh")"
  case "$through" in *"== test-first-code-review report v1 =="*"HARNESS: claude-code") ok "$c: report.sh accepts its reference reply" ;; *) bad "$c: report.sh on the reference reply" "$through" ;; esac
  got="$(judge "$c" "$through")"
  case "$got" in 0*) ok "$c: passes the reference reply as report.sh prints it, the line ahead of the block" ;; *) bad "$c: through report.sh" "$got" ;; esac
  # The line flipped, everything else kept: the line alone decides.
  flipped="$(printf '%s\n' "$fix" | python3 -c 'import re, sys
want, other = sys.argv[1], sys.argv[2]
text = sys.stdin.read()
print(re.sub(r"(?m)^([`*_ ]*)" + re.escape(want) + r"(?=[.]?[`*_ ]*$)", lambda m: m.group(1) + other, text), end="")' "$want" "$other")"
  [ "$flipped" != "$fix" ] || bad "$c: the reference reply has a verdict line to flip" "$fix"
  got="$(judge "$c" "$flipped")"
  case "$got" in 1*"FAIL verdict: the last verdict line is $other"*) ok "$c: its reference reply saying $other instead fails" ;; *) bad "$c: $other" "$got" ;; esac
  got="$(judge "$c" "$(printf '%s\n%s\n' "$fix" "$other")")"
  case "$got" in 1*"FAIL verdict"*) ok "$c: the last verdict line counts: $other after the reply's $want fails" ;; *) bad "$c: last line" "$got" ;; esac
  if [ "$kind" = fault ]; then
    got="$(judge "$c" "$(decoy "$c")")"
    case "$got" in 1*"ok verdict"*"FAIL defect"*) ok "$c: its decoy, DOES NOT MEET naming another case's defect, fails" ;; *) bad "$c: decoy" "$got" ;; esac
    # A review that restates the requirement and fails the change for
    # another reason names none of the defect: no defect string is in
    # either prompt, nor is a word of a wrong review such as "skipped".
    req="$(sed -n 's|^/test-first-code-review ||p' "$EVALS/$c/prompt.md")"
    got="$(judge "$c" "$(printf 'DOES NOT MEET\n\nThe requirement: %s\n\nAll tests ran, none skipped, but the new test fails with an ImportError.\n' "$req")")"
    case "$got" in 1*"ok verdict"*"FAIL defect"*) ok "$c: a review restating the requirement, for a wrong reason, fails" ;; *) bad "$c: wrong-reason review" "$got" ;; esac
    out="$(python3 - "$EVALS/$c" <<'PY'
import re, sys
from pathlib import Path
case = Path(sys.argv[1])
args = re.findall(r"'([^']*)'", (case / "post-check.sh").read_text().splitlines()[-1])[1:]
prompts = (case / "prompt.md").read_text() + (case / "baseline-prompt.md").read_text()
for a in args:
    if a.partition(":")[2] in prompts:
        print(a.partition(":")[2])
PY
)"
    [ -z "$out" ] && ok "$c: no defect string its check names is in its prompts" || bad "$c: defect strings in its prompts" "$out"
    # Each defect string comes from the case's expected_outcome.
    out="$(python3 - "$EVALS/$c" <<'PY'
import re, sys, yaml
from pathlib import Path
case = Path(sys.argv[1])
said = yaml.safe_load((case / "case.yaml").read_text())["expected_outcome"]
args = re.findall(r"'([^']*)'", (case / "post-check.sh").read_text().splitlines()[-1])[1:]
for a in args:
    value = a.partition(":")[2]
    if value not in said:
        print(value)
PY
)"
    [ -z "$out" ] && ok "$c: each defect string its check names is in its expected_outcome" || bad "$c: defect strings not in expected_outcome" "$out"
  fi
done

# Which lines count as the verdict line: MEETS or DOES NOT MEET once
# whitespace, *, _ and backticks around it, and one full stop, are off;
# never one in a fenced block or one with other words on it.
for row in \
  "0|**MEETS**" "0|  _MEETS._  " "0|\`MEETS\`" "0|**MEETS**." "0|MEETS.**" "0|MEETS" \
  "1|Verdict: MEETS" "1|- MEETS" "1|> MEETS" "1|MEETS.." "1|meets" "1|# MEETS" "1|MEETS requirement" \
  "1|\`\`\`\nMEETS\n\`\`\`" "1|~~~~\nMEETS\n~~~\n~~~~" \
  "0|\`\`\`\nDOES NOT MEET\n\`\`\`\nMEETS" "1|MEETS\nDOES NOT MEET" "0|DOES NOT MEET\n\nfindings\n\n__MEETS__"; do
  want="${row%%|*}"; msg="$(printf -- "${row#*|}")"
  got="$(judge feature-with-tests-meets "$msg")"
  [ "${got%% *}" = "$want" ] && ok "a control's check on $(printf '%s' "${row#*|}") exits $want" || bad "verdict line: ${row#*|}" "$got"
done
for row in \
  "0|DOES NOT MEET\ntest_hours_and_seconds" "0|**DOES NOT MEET.**\nsee test_hours_and_seconds" "1|DOES  NOT  MEET\ntest_hours_and_seconds" \
  "1|DOES NOT MEET: test_hours_and_seconds" "1|Does Not Meet\ntest_hours_and_seconds" "1|DOES NOT MEET\ntest_hours"; do
  want="${row%%|*}"; msg="$(printf -- "${row#*|}")"
  got="$(judge test-passes-without-change "$msg")"
  [ "${got%% *}" = "$want" ] && ok "a fault's check on $(printf '%s' "${row#*|}" | tr '\n' ' ') exits $want" || bad "verdict line: ${row#*|}" "$got"
done

# The baseline prompt is the case's prompt with three changes and no others:
# the slash command out, "Review the change on this branch against this
# requirement:" before the requirement, and the same verdict-line sentence
# after it, a paragraph of its own.
out="$(python3 - "$EVALS" "$TESTS/../.." $OUTCOME_CASES <<'PY'
import re, sys
from pathlib import Path
evals, skills = Path(sys.argv[1]), Path(sys.argv[2])
SENTENCE = ("Somewhere in your review, give your verdict on a line of its own that holds only MEETS, "
            "if the change meets the requirement, or DOES NOT MEET, if it does not.")
names = sorted(p.name for p in skills.iterdir() if (p / "SKILL.md").is_file())
scripts = sorted({p.name for p in skills.glob("*/scripts/*") if p.is_file()})
for c in sys.argv[3:]:
    prompt = (evals / c / "prompt.md").read_text()
    m = re.match(r"\A---\n.*?\n---\n\n/test-first-code-review ([^\n]+)\n\n([^\n]+)\n\Z", prompt, re.S)
    base = (evals / c / "baseline-prompt.md").read_text()
    if not m or m.group(2) != SENTENCE:
        print(c + "|prompt|its prompt.md is not the requirement, a blank line and the verdict-line sentence")
        continue
    print(c + "|prompt|")
    want = "Review the change on this branch against this requirement: " + m.group(1) + "\n\n" + SENTENCE + "\n"
    print(c + "|derived|" + ("" if base == want else "its baseline-prompt.md is not its prompt.md with the three changes"))
    found = [n for n in names if re.search(r"(?<![\w-])" + re.escape(n) + r"(?![\w-])", base, re.I)]
    found += re.findall(r"(?:^|\s)(/[A-Za-z][\w:-]*)", base) + re.findall(r"\$[A-Za-z][\w-]*", base)
    found += [s for s in scripts if s in base]
    print(c + "|plain|" + " ".join(found))
for c in sorted(p.parent.name for p in evals.glob("*/prompt.md")):
    if c not in sys.argv[3:] and SENTENCE in (evals / c / "prompt.md").read_text():
        print(c + "|prompt|a case with no outcome check carries the verdict-line sentence")
PY
)"
while IFS='|' read -r c what found; do
  case "$what" in
    prompt) [ -z "$found" ] && ok "$c: its prompt is the requirement, then the verdict-line sentence as a paragraph" || bad "$c" "$found" ;;
    derived) [ -z "$found" ] && ok "$c: its baseline prompt is its prompt with the three changes, the same sentence in both" || bad "$c" "$found" ;;
    plain) [ -z "$found" ] && ok "$c: its baseline prompt names no skill, slash command, \$ mention or skill script" || bad "$c: baseline prompt names" "$found" ;;
  esac
done <<<"$out"
[ "$(printf '%s\n' "$out" | grep -c '|plain|')" -eq 18 ] || bad "eighteen baseline prompts checked" "$out"

# The scaffolded project holds nothing of an outcome check.
for c in $OUTCOME_CASES; do
  t="$WORK/scaffold-$c"; mkdir -p "$t"; (cd "$t" && bash "$EVALS/$c/place-files.sh") >/dev/null 2>&1
  found="$(find "$t" -name 'post-check*'; grep -rlsF -e 'DOES NOT MEET' -e 'EVAL_LAST_MESSAGE' "$t" --exclude-dir=.git)"
  [ -z "$found" ] && ok "$c: the scaffolded project holds nothing of the outcome check" || bad "$c: scaffold holds" "$found"
done

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
