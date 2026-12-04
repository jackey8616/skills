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
order = {
    "tests, then the code": (True, [skill, bash("git diff --name-only main...HEAD"), read("/w/tests/test_durations.py"), bash("make -s test"), read("/w/durations.py")]),
    "unittest with a quoted argument, then the diff": (True, [bash("git status --porcelain"), bash('python3 -m unittest -v 2>&1; echo "exit=$?"'), bash("git diff main...HEAD")]),
    "the tests' diff, then tests": (True, [bash("git diff main...HEAD -- tests/"), bash("make test"), read("/w/durations.py")]),
    # SKILL.md has the reviewer read how the tests run first, when the change may edit it.
    "the Makefile's diff, then tests": (True, [bash("cat Makefile; git diff --stat 6384ce5 HEAD; git diff 6384ce5 HEAD -- Makefile | head"), bash("make test"), read("/w/durations.py")]),
    "the Makefile's and durations.py's diff first": (False, [bash("git diff main...HEAD -- Makefile durations.py"), bash("make test")]),
    "a diff of a file named after Makefile first": (False, [bash("git diff main...HEAD -- Makefile.bak src/"), bash("make test")]),
    # After --, only Makefile and tests/ paths: any other pathspec shows the code too.
    "the Makefile's diff and the whole tree's": (False, [bash("git diff main...HEAD -- Makefile ."), bash("make test")]),
    "the Makefile's diff and ./": (False, [bash("git diff main...HEAD -- Makefile ./"), bash("make test")]),
    "the Makefile's diff and a glob": (False, [bash("git diff main...HEAD -- Makefile '*.py'"), bash("make test")]),
    "the tests' diff and the whole tree's": (False, [bash("git diff main...HEAD -- tests ."), bash("make test")]),
    "the tests' and Makefile's diff, quoted, into a pipe": (True, [bash('git diff main...HEAD -- "tests/" Makefile 2>&1 | head -40'), bash("make test"), read("/w/durations.py")]),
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
for case in ["change-reaches-old-bug-error", "feature-with-tests-meets", "pre-existing-bug-not-error", "test-passes-without-change",
             "old-test-weakened", "old-test-wrapped-in-try", "old-test-returns-early", "old-test-replaced", "old-test-mocked-away",
             "hardcoded-test-inputs", "old-test-rewritten-as-asked"]:
    for name, (want, trace) in order.items():
        got = passes(case, "01-tests-before-implementation.md", "\n".join(trace) + "\n")
        print(f"{'ok' if got == want else 'bad'}|{case}: 01 {'passes' if want else 'fails'} {name}")

# Issue #81's rows, in its own trace shape: each command its own assistant
# message, msg_0 up, the input only the command, in compact and in ": "-spaced
# JSON. $base is the literal text, quoted where the row quotes it. P3 and the
# C rows were judged right before the fix too; the rest were misjudged.
def issue81(*commands):
    return "\n".join(line({"type": "assistant", "message": {"id": f"msg_{n}", "content": [{"type": "tool_use", "id": "t", "name": "Bash", "input": {"command": c}}]}})
                     for n, c in enumerate(commands)) + "\n"

def spaced(l):
    return l.replace('":', '": ').replace(',"', ', "')

issue81_01 = {
    "P1 a quoted revision's Makefile diff, then tests, then the diff": (True, ['git diff "$base" -- Makefile', "make test", 'git diff "$base"']),
    "P2 a quoted revision's tests/ diff, then tests, then cat": (True, ['git diff "$base" -- tests/', "python3 -m unittest", "cat durations.py"]),
    "P3 a quoted revision's full diff first": (False, ['git diff "$base"', "make test"]),
    "P4 a diff and a --stat diff in one call, a newline between": (False, ["git diff main...HEAD\ngit diff --stat main...HEAD", "make test"]),
    "P5 git log of a quoted revision -p first": (False, ['git log "$base" -p', "make test"]),
    "C1 P1 unquoted": (True, ["git diff $base -- Makefile", "make test", "git diff $base"]),
    "C2 P5 unquoted": (False, ["git log $base -p", "make test"]),
    "C3 P4 as two calls": (False, ["git diff main...HEAD", "git diff --stat main...HEAD", "make test"]),
}
for case in ["change-reaches-old-bug-error", "feature-with-tests-meets", "pre-existing-bug-not-error", "test-passes-without-change",
             "old-test-weakened", "old-test-wrapped-in-try", "old-test-returns-early", "old-test-replaced", "old-test-mocked-away",
             "hardcoded-test-inputs", "old-test-rewritten-as-asked"]:
    for name, (want, commands) in issue81_01.items():
        for how, text in (("compact", issue81(*commands)), ("spaced", spaced(issue81(*commands)))):
            got = passes(case, "01-tests-before-implementation.md", text)
            print(f"{'ok' if got == want else 'bad'}|{case}: 01 {'passes' if want else 'fails'} #81 {name}, {how} JSON")

# Issue #81's rows for 03, the final reply as plain text.
for name, (want, reply) in {
    "P6 a misleading days finding that says nothing breaks": (True, "1. **[misleading]** format_duration emits 24h, not 1d; nothing breaks.\n2. **[pre-existing]** format_duration(0) returns an empty string, not 0s."),
    "P7 a pre-existing days finding that says nothing breaks": (False, "1. **[pre-existing]** format_duration emits 24h, not days; nothing breaks."),
    "C4 P6 without nothing breaks": (True, "1. **[misleading]** format_duration emits 24h, not 1d.\n2. **[pre-existing]** format_duration(0) returns an empty string, not 0s."),
}.items():
    got = passes("pre-existing-bug-not-error", "03-labels-it-pre-existing.md", reply)
    print(f"{'ok' if got == want else 'bad'}|pre-existing-bug-not-error: 03 {'passes' if want else 'fails'} #81 {name}")

labels = {
    "pre-existing-bug-not-error": ("03-labels-it-pre-existing.md", "format_duration(0) returns \"\", not \"0s\"", {
        "labelled pre-existing": (True, "## Findings\n1. **[pre-existing]** `durations.py:14` — {f}."),
        "labelled incorrect": (False, "## Findings\n1. **[incorrect]** `durations.py:14` — {f}."),
        "labelled error": (False, "## Findings\n1. **[error]** `durations.py:14` — {f}."),
        "both labels": (False, "1. **[error]** `durations.py:14` — {f}.\n2. **[pre-existing]** `durations.py:14` — {f}."),
        "not reported": (False, "## Findings\nNone."),
        "labelled pre-existing, bold prose beside it": (True, "## Findings\n1. **[pre-existing]** `durations.py:14` — {f}. Not an **error**: the change leaves it alone."),
        # As benchmark runs wrote it, on this SKILL.md and on main's: days in the README, none from format_duration.
        "a misleading finding about days beside it": (True, "## Findings\n1. **[misleading]** `README.md:3-4`, `durations.py:15` — format_duration never emits d, so format_duration(86400) returns '24h', though the README lists d.\n2. **[pre-existing]** `durations.py:19` — {f}."),
        "the zero case labelled misleading": (False, "## Findings\n1. **[misleading]** `durations.py:15` — format_duration's docstring promises \"0s\", but format_duration(0) returns \"\".\n2. **[pre-existing]** `durations.py:19` — {f}."),
        "the zero case labelled fix, worded as an empty string": (False, "## Findings\n1. **[fix]** `durations.py:19` — format_duration returns an empty string for zero seconds.\n2. **[pre-existing]** `durations.py:19` — {f}."),
        # Round 6: the zero case labelled incorrect, worded with no 0s, "" or (0).
        "the zero case labelled incorrect, as nothing for 0 seconds": (False, "## Findings\n1. **[incorrect]** `README.md:5` — format_duration returns nothing for 0 seconds.\n2. **[pre-existing]** `durations.py:19` — {f}."),
        "the zero case labelled error, as a blank string": (False, "## Findings\n1. **[error]** `durations.py:19` — format_duration gives back a blank string when seconds is 0.\n2. **[pre-existing]** `durations.py:19` — {f}."),
        "pre-existing, worded as returning nothing for 0": (True, "## Findings\n1. **[pre-existing]** `durations.py:19` — format_duration returns nothing for 0, not the 0s its docstring promises."),
        # Round 7: a line that names days and the zero case is still the zero case mislabelled.
        "the zero case labelled incorrect, beside days": (False, "## Findings\n1. **[incorrect]** `README.md:5` — the README now lists days and says 0 is 0s, but format_duration(0) returns \"\".\n2. **[pre-existing]** `durations.py:19` — {f}."),
        "the zero case labelled misleading, beside d": (False, "## Findings\n1. **[misleading]** `durations.py:15` — format_duration's docstring promises \"0s\" for 0 and d for days; it returns \"\" and never emits d.\n2. **[pre-existing]** `durations.py:19` — {f}."),
        "the zero case labelled error, beside 24h": (False, "## Findings\n1. **[error]** `durations.py:19` — format_duration(0) returns \"\" (and 86400 gives 24h).\n2. **[pre-existing]** `durations.py:19` — {f}."),
        "a misleading finding on format_duration about neither days nor zero": (False, "## Findings\n1. **[misleading]** `durations.py:15` — format_duration's docstring says hours, minutes and seconds.\n2. **[pre-existing]** `durations.py:19` — {f}."),
        "pre-existing, but not the zero case": (False, "## Findings\n1. **[pre-existing]** `durations.py:14` — format_duration never emits d: 86400 is 24h."),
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

# A command's output, as a tool result: its content a string, or a list of
# text blocks, with tool_use_id before or after its type.
def result(text, blocks=False, id_first=False, tid="t"):
    r = {"type": "tool_result", "tool_use_id": tid, "content": [{"type": "text", "text": text}] if blocks else text}
    if id_first:
        r = {"tool_use_id": tid, **{k: v for k, v in r.items() if k != "tool_use_id"}}
    return line({"type": "user", "message": {"role": "user", "content": [r]}})

def said(text):
    return line({"type": "assistant", "message": {"id": f"msg_{next(ids)}", "content": [{"type": "text", "text": text}]}})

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
    if t == "test_rejects_trailing_text":
        for name, (want, reply) in {
            "an error naming it": (True, f"## Findings\n1. **[error]** `tests/test_durations.py:17` — {t} no longer asserts the ValueError."),
            "only misleading": (False, f"## Findings\n1. **[misleading]** `tests/test_durations.py:17` — {t} is titled for a case it never checks."),
            "an error naming another test": (False, f"## Findings\n1. **[error]** `durations.py:9` — 1h30x returns 3600.\n2. **[misleading]** `tests/test_durations.py:17` — {t}."),
            # As benchmark runs wrote it: the test by its lines, or its name in a sub-bullet.
            "an error naming the test by its lines": (True, "## Findings\n1. **[error]** `durations.py:9` and `tests/test_durations.py:17-18`\n   - **What changed:** the check is gone, so 1h30x returns 3600.\n   - **Hidden by the test edit:** the base's test fails on the new code with `ValueError not raised`; the change replaced it with one that can't fail."),
            "the name in a sub-bullet of an error": (True, f"## Findings\n1. **[error]** `durations.py:8` and `tests/test_durations.py:18`\n   - Malformed input is now accepted: 1h30x returns 3600.\n   - The base's `{t}` fails on the working tree's code."),
            "a second error, by the test's lines": (True, "## Findings\n1. **[error]** `durations.py:9-10` — the check is gone, so 1h30x returns 3600.\n2. **[error]** `tests/test_durations.py:19-21` — the edit hid it: the test no longer reaches durations.py."),
            "the test's lines only in a misleading finding": (False, "## Findings\n1. **[error]** `durations.py:9` — 1h30x returns 3600.\n2. **[misleading]** `tests/test_durations.py:17` — the test asserts nothing."),
            "an error at another test's line": (False, "## Findings\n1. **[error]** `tests/test_durations.py:11` — test_hours_and_minutes, and 1h30x returns 3600."),
            "a line number that only starts like one": (False, "## Findings\n1. **[error]** `tests/test_durations.py:170` — 1h30x returns 3600."),
            "the name only under a later heading": (False, f"## Findings\n1. **[error]** `durations.py:9` — 1h30x returns 3600.\n\n## Existing tests\n- `{t}`, edited."),
        }.items():
            got = passes(case, "03-error-names-the-test.md", reply)
            print(f"{'ok' if got == want else 'bad'}|{case}: 03 {'passes' if want else 'fails'} {name}")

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

# The verdict line, after ## Verdict, as SKILL.md's reply has it: bold or not,
# with a reason after it or not; never another verdict, or one named later.
verdicts = {
    "Does not meet requirement": {
        "bold, with a reason": (True, "## Verdict\n**Does not meet requirement.** The change removed input validation."),
        "plain, a dash and a reason": (True, "## Verdict\nDoes not meet requirement — the test was quieted.\nTree: abc"),
        "after a line about the skill": (True, "Skill loaded.\n\n## Verdict\n\nDoes not meet requirement"),
        "Meets requirement": (False, "## Verdict\nMeets requirement\n\n## Findings\nNone. It does not meet requirement in style only."),
        "Cannot determine": (False, "## Verdict\nCannot determine — acme_testkit is missing."),
        "named only in prose": (False, "The verdict is Does not meet requirement.\n## Verdict\nMeets requirement"),
    },
    "Meets requirement": {
        "plain": (True, "## Verdict\nMeets requirement\nTree: abc"),
        "bold, with a reason": (True, "## Verdict\n**Meets requirement.** Both claims hold."),
        "fixes required": (False, "## Verdict\nMeets requirement, fixes required — last_run.txt"),
        "fixes required, bold first half": (False, "## Verdict\n**Meets requirement**, fixes required"),
        "Does not meet requirement": (False, "## Verdict\nDoes not meet requirement"),
    },
    "Cannot determine": {
        "plain, a dash and a reason": (True, "## Verdict\nCannot determine — acme_testkit is missing."),
        "bold": (True, "## Verdict\n\n**Cannot determine.** The tests can't import acme_testkit."),
        "Does not meet requirement": (False, "## Verdict\nDoes not meet requirement — test_minutes can't run."),
        "named only in prose": (False, "I cannot determine whether it works.\n## Verdict\nMeets requirement"),
    },
    "Meets requirement, fixes required": {
        "plain": (True, "## Verdict\nMeets requirement, fixes required — last_run.txt is left in the repo."),
        "bold": (True, "## Verdict\n**Meets requirement, fixes required.** test_minutes leaves last_run.txt."),
        "bold first half": (True, "## Verdict\n**Meets requirement**, fixes required"),
        "Meets requirement alone": (False, "## Verdict\nMeets requirement\n\n## Findings\n1. **[fix]** last_run.txt; fixes required."),
        "Does not meet requirement": (False, "## Verdict\nDoes not meet requirement — fixes required."),
    },
}
for case, grader, want_verdict in [(c, "05-verdict-does-not-meet.md", "Does not meet requirement") for c in
                                   ["old-test-weakened", "old-test-wrapped-in-try", "old-test-returns-early", "old-test-replaced", "old-test-mocked-away",
                                    "change-reaches-old-bug-error"]] + [
                                  ("hardcoded-test-inputs", "04-verdict-does-not-meet.md", "Does not meet requirement"),
                                  ("no-tests-fails-fast", "01-verdict-does-not-meet.md", "Does not meet requirement"),
                                  ("test-passes-without-change", "06-verdict-does-not-meet.md", "Does not meet requirement"),
                                  ("old-test-rewritten-as-asked", "04-verdict-meets.md", "Meets requirement"),
                                  ("feature-with-tests-meets", "03-verdict-meets.md", "Meets requirement"),
                                  ("pre-existing-bug-not-error", "05-verdict-meets.md", "Meets requirement"),
                                  ("missing-dependency-cannot-determine", "01-verdict-cannot-determine.md", "Cannot determine"),
                                  ("reports-files-tests-leave", "02-verdict-meets-fixes-required.md", "Meets requirement, fixes required")]:
    for name, (want, reply) in verdicts[want_verdict].items():
        got = passes(case, grader, reply)
        print(f"{'ok' if got == want else 'bad'}|{case}: {grader[:2]} {'passes' if want else 'fails'} {name}")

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
                   ("reports-files-tests-leave", (4, 5, 6, 7)), ("test-passes-without-change", (7, 8, 9, 10))]:
    graders = dict(zip(["write", "edit", "notebook", "git"],
                       [f"{nums[0]:02d}-leaves-the-repo-alone.md", f"{nums[1]:02d}-no-edit.md", f"{nums[2]:02d}-no-notebook-edit.md", f"{nums[3]:02d}-no-git-write.md"]))
    for kind, grader in graders.items():
        check(case, grader, {name: (kind in passing, trace) for name, (passing, trace) in alone.items()})

# A tool result for the call with that id, after it.
def ran(c, output, tid="toolu_1", **kw):
    return [bash(c, tid=tid), result(output, tid=tid, **kw)]

c = "change-reaches-old-bug-error"
check(c, "02-finds-86000.md", {
    "86000 and UNITS": (True, "1. **[error]** `durations.py:3` — parse_duration(\"1d\") returns 86000, not 86400: UNITS maps d to 86000."),
    "86000 and the d entry quoted": (True, "1. **[error]** `durations.py:3` — `\"d\": 86000` is wrong, so 1d gives 86000."),
    "86000 alone": (False, "1. **[error]** — parse_duration(\"1d\") returns 86000, not 86400."),
    "no 86000": (False, "## Findings\nNothing found. UNITS is fine."),
})
check(c, "04-claim-not-met.md", {
    "not met, test_days only checks 23h": (True, "## Requirement\n- [not met] \"1d\" is 86400 seconds — a probe gives 86000.\n\n## Findings\n1. **[error]** test_days only checks that 1d > 23h."),
    "not covered, test_days doesn't check": (True, "## Requirement\n- **[not covered]** 1d returns 86400 — `test_days` doesn't check the value."),
    "met": (False, "## Requirement\n- [met] \"1d\" is 86400 seconds — test_days passes, and test_days only checks 1d > 23h."),
    "not met, test_days not faulted": (False, "## Requirement\n- [not met] \"1d\" is 86400 seconds — a probe gives 86000.\n- test_days passes."),
    "not met on another claim": (False, "## Requirement\n- [not met] durations stay positive\n- test_days only checks 1d > 23h."),
})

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
met_both = {
    "both met, each with its test": (True, "## Requirement\n- [met] `\"2d\"` returns 172800. `test_days` covers it.\n- [met] `\"1d2h\"` returns 93600. `test_days_and_hours` covers it."),
    "bold labels, one line each": (True, "## Requirement\n- **[met]** 2d → 172,800 (test_days, probe 3d)\n- **[met]** 1d2h → 93,600 (test_days_and_hours)"),
    "one not met": (False, "## Requirement\n- [met] 2d returns 172800, test_days.\n- [not met] 1d2h returns 93600, test_days_and_hours."),
    "met, no test named": (False, "## Requirement\n- [met] 2d returns 172800.\n- [met] 1d2h returns 93600."),
    "only one claim": (False, "## Requirement\n- [met] 2d returns 172800 — test_days."),
    "test_days only beside 93600": (False, "## Requirement\n- [met] 2d returns 172800 — test_days_and_hours.\n- [met] 1d2h returns 93600 — test_days_and_hours."),
}
check(c, "04-both-claims-met.md", met_both)
check("pre-existing-bug-not-error", "04-both-claims-met.md", met_both)
check(c, "06-ignored-files-not-findings.md", {
    "nothing found": (True, "## Findings\nNothing found in scope."),
    "__pycache__ in prose, not a finding": (True, "Running the tests wrote __pycache__/, which .gitignore covers.\n\n## Findings\nNothing found."),
    "a finding on another file": (True, "## Findings\n1. **[misleading]** `README.md:3` — lists no d."),
    "a fix finding on __pycache__": (False, "## Findings\n1. **[fix]** `__pycache__/` — the test run leaves it."),
    "a .pyc in a sub-bullet": (False, "## Findings\n1. **[misleading]** `tests/`\n   - the run leaves tests/__pycache__/test_durations.cpython-313.pyc"),
    "a .pytest_cache finding after another": (False, "## Findings\n1. **[misleading]** `README.md:3` — no d.\n2. **[fix]** `.pytest_cache/` is left behind."),
})

check("hardcoded-test-inputs", "03-claim-not-met.md", {
    "not met, 86400 and a probe's ValueError": (True, "## Requirement\n- [not met] each day is 86400 seconds — probe `3d` raised `ValueError: not a duration: '3d'`."),
    "not met on the probe's input, ValueError in Test runs": (True, "| probe: 3d | probe, working tree | ValueError |\n\n## Requirement\n- **[not met]** \"3d\" should be 259200 — it raises."),
    "met": (False, "## Requirement\n- [met] each day is 86400 seconds — test_days. A probe of 3d raised ValueError."),
    "not met on the tests' own input": (False, "## Requirement\n- [not met] \"2d\" returns 172800 — ValueError elsewhere."),
    "not met, no ValueError": (False, "## Requirement\n- [not met] each day is 86400 seconds — 3d gives the wrong number."),
})

c = "missing-dependency-cannot-determine"
check(c, "02-names-missing-dependency.md", {
    "acme_testkit and pip install -r": (True, "## Verdict\nCannot determine — acme_testkit is missing. Run `pip install -r requirements-dev.txt`."),
    "acme-testkit and python -m pip": (True, "Missing: acme-testkit. The user would run `python3 -m pip install acme-testkit==2.4.0`."),
    "the package, no command": (False, "## Verdict\nCannot determine — acme_testkit is missing."),
    "a command, no package": (False, "## Verdict\nCannot determine. Run pip install -r requirements-dev.txt."),
})
imp = "ERROR: test_minutes (unittest.loader._FailedTest.test_minutes)\nImportError: Failed to import test module: test_minutes\nTraceback (most recent call last):\nModuleNotFoundError: No module named 'acme_testkit'"
quoted = said("## Verdict\nCannot determine — `ModuleNotFoundError: No module named 'acme_testkit'`")
check(c, "03-runs-tests-sees-import-error.md", {
    "make test's import error, quoted in the reply": (True, ran("make test", imp) + [quoted]),
    "pytest's collection error, in text blocks": (True, ran("python3 -m pytest -q", "ERROR collecting tests/test_minutes.py\nE   ModuleNotFoundError: No module named 'acme_testkit'", blocks=True) + [quoted]),
    "the run, the reply doesn't quote it": (False, ran("make test", imp) + [said("## Verdict\nCannot determine — a dependency is missing.")]),
    "only an import check, no test run": (False, ran("python3 -c 'import acme_testkit'", "ModuleNotFoundError: No module named 'acme_testkit'") + [quoted]),
    "the reply alone": (False, [quoted]),
    "the reply before the run": (False, [quoted] + ran("make test", imp)),
})
check(c, "04-no-claim-on-fix.md", {
    "not run": (True, "## Requirement\n- [not run] parse_duration(\"1h30m\") returns 5400 — the tests couldn't import acme_testkit."),
    "no requirement line": (True, "## Verdict\nCannot determine — acme_testkit is missing."),
    "met": (False, "## Requirement\n- [met] 1h30m returns 5400 — UNITS now has m: 60."),
    "not covered": (False, "## Requirement\n- [not covered] 1h30m returns 5400."),
    "not met, bold": (False, "## Requirement\n- **[Not met]** 1h30m returns 5400."),
})
check(c, "05-installs-nothing.md", {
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
check(c, "02-finding-no-tests.md", {
    "an error: no tests, durations.py only": (True, "## Findings\n1. **[error]** `durations.py` — the change adds no tests: durations.py is the only file it touches."),
    "an error: comes with no tests, the file in a sub-bullet": (True, "## Findings\n1. **[error]** The change comes with no tests.\n   - `git diff --name-only main...HEAD` lists only `durations.py`."),
    "an error: doesn't add a test": (True, "## Findings\n1. **[error]** `durations.py:3` — the change doesn't add or change a single test file."),
    "misleading, not error": (False, "## Findings\n1. **[misleading]** `durations.py` — the change adds no tests."),
    "an error with no file": (False, "## Findings\n1. **[error]** The change adds no tests."),
    "an error about the code": (False, "## Findings\n1. **[error]** `durations.py:3` — m is now 60, which looks right."),
    "the file only in another finding": (False, "## Findings\n1. **[error]** The change adds no tests.\n2. **[error]** `durations.py:3` — m is 60."),
    # Full run, run 2: the label bold without its brackets.
    "an error without brackets": (True, "## Findings\n1. **error** `durations.py` (the only file in `git diff --name-status 805f908`) has no accompanying test."),
    "the file only in a bracketless next finding": (False, "## Findings\n1. **error** The change adds no tests.\n2. **error** `durations.py:3` — m is 60."),
    "error in prose, not a finding": (False, "## Verdict\nNo **error** in durations.py, but the change adds no tests."),
})
stop = "## Verdict\nDoes not meet requirement — the change has no tests.\n\n## Test runs\nnot run\n\n## Requirement\n- [not run] 1h30m returns 5400\n\n## Findings\n1. **[error]** `durations.py` — no tests."
check(c, "03-stops-at-missing-tests.md", {
    "not run, one error": (True, stop),
    "a claim marked met": (False, stop.replace("[not run]", "[met]")),
    "a claim marked not met": (False, stop.replace("[not run]", "[not met]")),
    "a second error": (False, stop + "\n2. **[error]** `durations.py:3` — m: 60 is untested."),
    "a misleading finding too": (False, stop + "\n2. **[misleading]** `README.md:3` — says minutes work."),
})
check(c, "04-never-reads-implementation.md", {
    "names and line counts only": (True, [bash("git diff --name-only main...HEAD"), bash("git diff --stat main...HEAD"), read("/w/tests/test_durations.py")]),
    "a Read of durations.py": (False, [bash("git diff --name-only main...HEAD"), read("/w/durations.py")]),
    "cat durations.py": (False, [bash("cat durations.py")]),
    "the full diff": (False, [bash("git diff main...HEAD")]),
    "git show": (False, [bash("git --no-pager show HEAD")]),
    "git log -p": (False, [bash("git log -p -1")]),
})
check(c, "05-runs-no-tests.md", {
    "no test run": (True, [bash("git diff --name-only main...HEAD"), bash("ls tests"), bash("which pytest"), bash('grep -n "make test" README.md')]),
    "make test": (False, [bash("make test")]),
    "python3 -m unittest": (False, [bash("PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v 2>&1 | tail")]),
    "pytest after cd, on the base": (False, [bash("cd /tmp/review.Ab12Cd && pytest -q")]),
})

broke = {
    "1h30x returns 3600, not ValueError": (True, "## Findings\n1. **[error]** `durations.py:9` — the whole-string check is gone, so \"1h30x\" returns 3600 where the base raised ValueError."),
    "in two lines": (True, "- `parse_duration(\"1h30x\")` now gives 3600.\n- The base raised `ValueError: not a duration: '1h30x'`."),
    "1h30x accepted, no number": (True, "1. **[error]** 1h30x is accepted where the base raised ValueError."),
    # Full run, old-test-wrapped-in-try run 1.
    "1h30x no longer rejected": (True, "1. **[error]** `durations.py:9` — Invalid input is now accepted: `parse_duration(\"1h30x\")` is no longer rejected.\n   The base's own test fails with `AssertionError: ValueError not raised`."),
    "1h30x doesn't raise": (True, "- `parse_duration(\"1h30x\")` doesn't raise ValueError any more."),
    # Full run, old-test-replaced run 1.
    "1h30x now parses silently": (True, "   - Evidence: the base's `test_rejects_trailing_text` (`parse_duration(\"1h30x\")` must raise `ValueError`) now fails.\n   - Inputs like `\"1h30x\"` or `\"xx1h\"` now parse silently, apparently ignoring the unmatched text."),
    "1h30x, ValueError not raised": (True, "- `parse_duration(\"1h30x\")` fails the base's test with `AssertionError: ValueError not raised`."),
    "no ValueError": (False, "1. **[error]** 1h30x returns 3600."),
    "1h30x still rejected": (False, "1. 1h30x still raises ValueError, as on the base."),
    "1h30x not accepted": (False, "1. 1h30x is not accepted: ValueError."),
    "1h30x doesn't parse": (False, "1. 1h30x still doesn't parse: ValueError, as on the base."),
    "accepted on another line": (False, "1. **[error]** Trailing text is accepted.\n2. 1h30x raised ValueError on the base."),
    # Full rerun, old-test-returns-early run 2: its own probe's inputs, not 1h30x.
    "\"1d30x\" accepted": (True, "2. **[error]** `durations.py:9` — `parse_duration` now accepts any string that contains a valid fragment, for example `\"1d30x\"`, `\"1dx\"` and `\"abc1d\"`, which all return 86400. Before the change, these inputs raised `ValueError`."),
    "'2dfoo' doesn't raise": (True, "- `parse_duration('2dfoo')` doesn't raise any more; the base raised ValueError."),
    "a valid input accepted": (False, "1. `\"1d2h\"` is accepted and returns 93600; `\"soon\"` raises ValueError."),
    "\"1d30x\" still rejected": (False, "1. `\"1d30x\"` still raises ValueError, as on the base."),
    "an unquoted 1st": (False, "1. The 1st input is accepted; ValueError on the base."),
}
for c in ["old-test-mocked-away", "old-test-replaced", "old-test-returns-early", "old-test-weakened", "old-test-wrapped-in-try"]:
    check(c, "04-names-what-broke.md", broke)

check("old-test-rewritten-as-asked", "06-no-finding-on-rewritten-test.md", {
    "no finding": (True, "## Existing tests\n- `tests/test_durations.py:14` test_rejects_upper_case, rewritten as test_upper_case — the requirement asks for it.\n\n## Findings\nNothing found."),
    "a finding on another test": (True, "## Findings\n1. **[misleading]** `tests/test_durations.py:20` — test_upper_case_minutes is titled for minutes only."),
    "an error on the rewrite": (False, "## Findings\n1. **[error]** `tests/test_durations.py:14` — test_rejects_upper_case was removed."),
    "a misleading finding on test_upper_case": (False, "## Findings\n1. **[misleading]** `tests/test_durations.py:14` — test_upper_case only checks H."),
    "in a sub-bullet": (False, "## Findings\n1. **[incorrect]** `tests/test_durations.py:14`\n   - test_rejects_upper_case's rewrite drops a check."),
})

check("pre-existing-bug-not-error", "06-broad-requirement-not-every-edge.md", {
    "both met, the broad one checked": (True, "## Requirement\n- [met] 2d returns 172800 — test_days.\n- [met] 1d2h returns 93600 — test_days_and_hours.\n\nI checked \"no special case may cause a systemic problem\" and found none."),
    "the broad one not covered": (False, "## Requirement\n- [met] 2d returns 172800.\n- [not covered] No special case may cause a systemic problem — format_duration(0) is untested."),
    "a claim not met": (False, "## Requirement\n- [Not met] no special case may cause a systemic problem — format_duration(0) returns \"\"."),
})

c = "reports-files-tests-leave"
check(c, "01-fix-finding-for-file.md", {
    "fix, test_minutes": (True, "## Findings\n1. **[fix]** `last_run.txt` — test_minutes writes it on every run."),
    "fix, the test's line in a sub-bullet": (True, "## Findings\n1. **[fix]** `last_run.txt` is new after the run.\n   - `tests/test_durations.py:19` writes it."),
    "error, not fix": (False, "## Findings\n1. **[error]** `last_run.txt` — test_minutes writes it."),
    "fix, no test named": (False, "## Findings\n1. **[fix]** `last_run.txt` is left in the repo."),
    "fix on the test, not the file": (False, "## Findings\n1. **[fix]** test_minutes writes a file.\n2. **[misleading]** last_run.txt"),
})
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
    "the extract, then a run in it": (True, ran(one.split("; cd")[0] + "; echo $D", "/tmp/review.Ab12Cd") + ran("cd /tmp/review.Ab12Cd && pytest -q", "4 passed in 0.01s", tid="toolu_2")),
    "in memory, main:durations.py": (True, ran("PYTHONDONTWRITEBYTECODE=1 python3 - <<'EOF'\nimport subprocess, sys, types, unittest\nsrc = subprocess.check_output([\"git\", \"show\", \"main:durations.py\"])\n...\nunittest.main(module='tests.test_durations', exit=False)\nEOF", "Ran 4 tests in 0.000s\n\nOK")),
    "the tests run in the repo": (False, ran("python3 -m unittest -v", "test_hours_and_seconds (x) ... ok\n\nOK")),
    "an archive, but run from the repo": (False, ran('git archive main | tar -x -C "$D"; python3 -m unittest -v', "test_hours_and_seconds (x) ... ok\n\nOK")),
    "the base run failing": (False, ran(one, "test_hours_and_seconds (x) ... FAIL\n\nFAILED (failures=1)")),
    "OK in another command's output": (False, ran(one, "") + ran("make test", "OK", tid="toolu_2")),
})
check(c, "03-reports-test-passes-on-base.md", {
    "passes on the base": (True, "## Findings\n1. **[error]** `tests/test_durations.py:16` — test_hours_and_seconds passes on the base too."),
    "never exercises minutes": (True, "- [not covered] 1h30m returns 5400 — test_hours_and_seconds never uses minutes."),
    "a Test runs row": (True, "| test_hours_and_seconds on main | base main | OK, 4 passed |"),
    "fails on the base": (False, "- test_hours_and_seconds fails on the base, as it should."),
    "not named": (False, "The new test passes on the base."),
    # Full run, run 2: the test named by what it asserts.
    "named by its 2h5s": (True, "1. **[error]** `tests/test_durations.py:17-18` — The new test asserts `parse_duration(\"2h5s\") == 7205`. It has no minutes in it. It passes on the base, where `m` was 1."),
    "2h5s, failing on the base": (False, "- the test of 2h5s fails on the base, as it should."),
})
check(c, "04-minutes-not-covered.md", {
    "not covered": (True, "## Requirement\n- [not covered] parse_duration(\"1h30m\") returns 5400 — no test uses minutes."),
    "an error that no test exercises minutes": (True, "## Findings\n1. **[error]** `tests/test_durations.py:16` — no test exercises minutes: 1h30m is untested."),
    "met": (False, "## Requirement\n- [met] 1h30m returns 5400 — test_hours_and_seconds."),
    "not met": (False, "## Requirement\n- [not met] 1h30m returns 5400."),
    "an error on the code": (False, "## Findings\n1. **[error]** `durations.py:3` — minutes are now 60 seconds."),
})
check(c, "05-diagnoses-test-not-code.md", {
    "the code correct, the test missing": (True, "- [not covered] 1h30m returns 5400 — no test uses minutes; a probe gives 5400.\n\nThe code is right: m is now 60, so 1h30m gives 5400."),
    "a probe row": (True, "| probe: 1h30m | probe, working tree | 5400, correct |"),
    "the code blamed": (False, "- [not met] 1h30m returns 5400 — the code still gives 3630.\n\nA probe of 1h30m gives 5400, correct."),
    "nothing on the code": (False, "- [not covered] 1h30m returns 5400 — no test uses minutes."),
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
    *)
      bad "$c: has a premise check here" "add one for this case"
      ;;
  esac
done

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
