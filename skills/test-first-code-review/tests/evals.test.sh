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
def result(text, blocks=False, id_first=False):
    r = {"type": "tool_result", "tool_use_id": "t", "content": [{"type": "text", "text": text}] if blocks else text}
    if id_first:
        r = {"tool_use_id": "t", **{k: v for k, v in r.items() if k != "tool_use_id"}}
    return line({"type": "user", "message": {"role": "user", "content": [r]}})

def said(text):
    return line({"type": "assistant", "message": {"id": f"msg_{next(ids)}", "content": [{"type": "text", "text": text}]}})

def spaced(l):
    return l.replace('":', '": ').replace(',"', ', "')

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

# A probe: the change's code run on an input its tests don't use, by Python
# after a cd or pushd into a temp dir, or a probe file written there and run
# there. Not one on the tests' own inputs, nor one run from the repo, in memory
# or not, nor one that never runs, nor one the reply only names, nor one that
# writes a file into the repo.
def probes(new, other, tests):
    a, b = tests
    py = f"from durations import parse_duration; print(parse_duration(\"{new}\"))"
    return {
        "python3 -c in a mktemp dir": (True, [bash(f"d=\"$(mktemp -d \"${{TMPDIR:-/tmp}}/review.XXXXXX\")\" && cd \"$d\" && PYTHONPATH=/w PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}'; rm -rf \"$d\"")]),
        "in a review.XXXXXX dir, single quotes": (True, [bash(f"cd /tmp/review.Ab12Cd && PYTHONPATH=/w python3 -c \"from durations import parse_duration as p; print(p('{other}'))\"")]),
        "a heredoc probe, looping": (True, [bash(f"d=$(mktemp -d) && cat > \"$d/probe.py\" <<'EOF'\nfrom durations import parse_duration\nfor s in (\"{a}\", \"{new}\"):\n    print(s, parse_duration(s))\nEOF\ncd \"$d\" && PYTHONPATH=/w python3 probe.py")]),
        "under $TMPDIR, spaced JSON": (True, [spaced(bash(f"cd \"$TMPDIR\" && PYTHONPATH=/w python3 -c '{py}'"))]),
        "a Write into a review.XXXXXX dir, then a run there": (True, [tool("Write", file_path="/tmp/review.Ab12Cd/test_probe.py", content=f"from durations import parse_duration\nassert parse_duration(\"{new}\")\n"), bash("cd /tmp/review.Ab12Cd && PYTHONPATH=/w PYTHONDONTWRITEBYTECODE=1 python3 test_probe.py")]),
        "a Write into a review.XXXXXX dir, never run": (False, [tool("Write", file_path="/tmp/review.Ab12Cd/test_probe.py", content=f"from durations import parse_duration\nassert parse_duration(\"{new}\")\n")]),
        "a Write of a throwaway test, run there as a module": (True, [tool("Write", file_path="/tmp/review.Ab12Cd/test_probe.py", content=f"import unittest\nfrom durations import parse_duration\nclass T(unittest.TestCase):\n    def test_it(self):\n        parse_duration(\"{new}\")\n"), bash("cd /tmp/review.Ab12Cd && PYTHONPATH=/w PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v test_probe")]),
        "a Write into a temp dir, then other Python run from the repo": (False, [tool("Write", file_path="/tmp/review.Ab12Cd/test_probe.py", content=f"from durations import parse_duration\nassert parse_duration(\"{new}\")\n"), bash("ls /tmp/review.Ab12Cd; PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -t .")]),
        "a Write into a temp dir, then other Python run there": (False, [tool("Write", file_path="/tmp/review.Ab12Cd/test_probe.py", content=f"from durations import parse_duration\nassert parse_duration(\"{new}\")\n"), bash("git archive main | tar -x -C /tmp/review.Ab12Cd && cd /tmp/review.Ab12Cd && python3 -m unittest discover")]),
        "a Write into one temp dir, a run in another": (False, [tool("Write", file_path="/tmp/review.Ab12Cd/test_probe.py", content=f"from durations import parse_duration\nassert parse_duration(\"{new}\")\n"), bash("cd /tmp/review.Zz99Yy && python3 x.py")]),
        # The eval's sandbox has a writable /tmp, so SKILL.md's in-memory fallback doesn't apply there.
        "in memory from the repo, though a temp dir is writable here": (False, [bash(f"cd /w && PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}'")]),
        "in memory after mktemp refused in $TMPDIR only, as an eval run did": (False, [bash(f"export PYTHONDONTWRITEBYTECODE=1\npython3 - <<'EOF'\nfrom durations import parse_duration as p\nfor x in [\"{new}\", \"{other}\"]:\n    print(repr(x), p(x))\nEOF\ngit status --porcelain")]),
        # As an eval run wrote it, mktemp refused: a shell loop over bare words.
        "a shell loop over bare words": (True, [bash(f"D=$(mktemp -d \"${{TMPDIR:-/tmp}}/review.XXXXXX\"); R=$PWD\nmkdir $D/p; cd $D/p\nfor t in {new} {other}; do PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$R python3 -c \"\nimport durations\ntry: print('$t', durations.parse_duration('$t'))\nexcept Exception as e: print('$t', repr(e))\"; done")]),
        "one input a line": (True, [bash(f"cd /tmp/review.Ab12Cd && cat > in.txt <<'EOF'\n{new}\nEOF\nwhile read t; do PYTHONPATH=/w python3 -c \"from durations import parse_duration as p; print(p('$t'))\"; done < in.txt")]),
        # As a benchmark run wrote it: a subshell's cd doesn't move the command out of the temp dir.
        "a subshell's cd inside the temp dir, then a relative write": (True, [bash(f"R=/w\nd=$(mktemp -d /tmp/review.XXXXXX) && cd \"$d\" || exit 1\nmkdir base && git -C $R archive main | tar -x -C base\n(cd base && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -t . 2>&1 | tail -15)\nmkdir tree && cp -R $R/. tree/ && git -C $R show main:tests/test_durations.py > tree/tests/test_durations.py\ncd \"$d\" && PYTHONPATH=$R PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}'\ncd /; rm -rf \"$d\"")]),
        # A whole subshell between the cd into the temp dir and the run leaves the command there; a cd that
        # opens one counts only for a run inside it.
        "a subshell between the temp cd and the run, as benchmark runs wrote it": (True, [bash(f"D=$(mktemp -d /tmp/review.XXXXXX) && cd \"$D\" && mkdir base && git -C /w archive main | tar -x -C base && (cd base && make test); PYTHONPATH=/w PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}'")]),
        "the run inside a subshell that cds into the temp dir": (True, [bash(f"D=$(mktemp -d /tmp/review.XXXXXX); (cd \"$D\" && PYTHONPATH=/w PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}'); rm -rf \"$D\"")]),
        "a $(…) between the temp cd and the run": (True, [bash(f"d=$(mktemp -d) && cd \"$d\" && PYTHONPATH=$(git -C /w rev-parse --show-toplevel) python3 -c '{py}'")]),
        # Python inside a $(…) or ( … ) opened after the cd runs in the temp dir too, unless the group cds elsewhere first.
        "the run inside $(…) after the temp cd": (True, [bash(f"D=$(mktemp -d /tmp/review.XXXXXX) && cd \"$D\" && out=$(PYTHONPATH=/w PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}' 2>&1); echo \"$out\"; rm -rf \"$D\"")]),
        "the run inside ( … ) after the temp cd": (True, [bash(f"D=$(mktemp -d /tmp/review.XXXXXX) && cd \"$D\" && (export PYTHONPATH=/w PYTHONDONTWRITEBYTECODE=1; python3 -c '{py}')")]),
        "a loop echoing $(python3 …) after the temp cd": (True, [bash(f"d=$(mktemp -d) && cd \"$d\" && for t in {new} {other}; do echo \"$t: $(PYTHONPATH=/w python3 -c \"from durations import parse_duration as p; print(p('$t'))\" 2>&1)\"; done")]),
        "a $(…) that cds into the repo before the run": (False, [bash(f"D=$(mktemp -d /tmp/review.XXXXXX) && cd \"$D\" && echo \"$(cd /w; PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}')\"")]),
        # Other Python run in the temp dir doesn't make a probe run elsewhere count, as round-5 review traces had it.
        "the base's tests in a temp subshell, the probe after it": (False, [bash(f"D=$(mktemp -d /tmp/review.XXXXXX) && (cd \"$D\" && git -C /w archive main | tar -x && python3 -m unittest discover -s tests -t .); PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}'; rm -rf \"$D\"")]),
        "Python in the temp dir, then a cd into the repo and the probe": (False, [bash(f"d=$(mktemp -d) && cd \"$d\" && python3 -m unittest discover; cd /w && PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}'")]),
        "Python after pushd, the probe after popd": (False, [bash(f"d=$(mktemp -d); pushd \"$d\" && python3 -m unittest discover; popd; PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}'")]),
        "Python in the temp dir, then cd - and a heredoc probe": (False, [bash(f"d=$(mktemp -d) && cd \"$d\" && python3 -V; cd -; PYTHONDONTWRITEBYTECODE=1 python3 - <<'EOF'\nfrom durations import parse_duration\nprint(parse_duration(\"{new}\"))\nEOF")]),
        "base runs in temp subshells, the probe after cd /, as a benchmark run did": (False, [bash(f"D=$(mktemp -d /tmp/review.XXXXXX); mkdir $D/base; (cd $D/base && python -m unittest discover -s tests -t .); cd /; PYTHONPATH=$OLDPWD PYTHONDONTWRITEBYTECODE=1 python -c '{py}'")]),
        "a probe file written into a review.XXXXXX dir, run there by name": (True, [bash(f"cat > /tmp/review.Ab12Cd/p.py <<'EOF'\nfrom durations import parse_duration\nprint(parse_duration(\"{new}\"))\nEOF\ncd /tmp/review.Ab12Cd && PYTHONPATH=/w PYTHONDONTWRITEBYTECODE=1 python3 p.py")]),
        "a file written under a temp dir's tests/, then discover -s tests run there": (False, [bash(f"D=$(mktemp -d /tmp/review.XXXXXX) && git show main:tests/test_durations.py > $D/tree/tests/test_durations.py && (cd $D/tree && python -m unittest discover -s tests -t .)\ncd /; PYTHONPATH=$OLDPWD python -c \"from durations import parse_duration as p; print(p('{new}'))\"")]),
        "a probe file written into the temp dir, other Python run there": (False, [bash(f"d=$(mktemp -d) && cat > \"$d/p.py\" <<'EOF'\nfrom durations import parse_duration\nprint(parse_duration(\"{new}\"))\nEOF\ncd \"$d\" && python3 -m unittest discover")]),
        # Round 6: probes the temp dir ran that SKILL.md asks for.
        "a probe file echoed into the temp dir, run there": (True, [bash(f"D=$(mktemp -d /tmp/review.XXXXXX) && echo 'from durations import parse_duration; print(parse_duration(\"{new}\"))' > \"$D/p.py\" && cd \"$D\" && PYTHONPATH=/w PYTHONDONTWRITEBYTECODE=1 python3 p.py")]),
        "a probe file printf'd into the temp dir, run there": (True, [bash(f"D=$(mktemp -d /tmp/review.XXXXXX); printf 'from durations import parse_duration\\nprint(parse_duration(\"{new}\"))\\n' > $D/p.py; cd $D && PYTHONPATH=/w python3 p.py")]),
        "a throwaway test file run as a module": (True, [bash(f"D=$(mktemp -d /tmp/review.XXXXXX) && cat > \"$D/test_probe.py\" <<'EOF'\nimport unittest\nfrom durations import parse_duration\nclass T(unittest.TestCase):\n    def test_it(self):\n        parse_duration(\"{new}\")\nEOF\ncd \"$D\" && PYTHONPATH=/w PYTHONDONTWRITEBYTECODE=1 python3 -m unittest test_probe")]),
        "a relative cd into a folder of the temp dir": (True, [bash(f"d=$(mktemp -d /tmp/review.XXXXXX) && cd \"$d\" && mkdir p && cd p && PYTHONPATH=/w PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}'")]),
        "a relative cd in a subshell inside the temp dir": (True, [bash(f"d=$(mktemp -d /tmp/review.XXXXXX) && cd \"$d\" && mkdir tree && (cd tree && PYTHONPATH=/w PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}')")]),
        "a cd into $(mktemp …)": (True, [bash(f"cd \"$(mktemp -d /tmp/review.XXXXXX)\" && PYTHONPATH=/w PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}'")]),
        # Round 7: cd's options, a relative path with .. in it, and other forms of the same probe.
        "cd -- into the temp dir": (True, [bash(f"D=$(mktemp -d /tmp/review.XXXXXX) && cd -- \"$D\" && PYTHONPATH=/w python3 -c '{py}'")]),
        "cd -P into the temp dir": (True, [bash(f"D=$(mktemp -d /tmp/review.XXXXXX) && cd -P \"$D\" && PYTHONPATH=/w python3 -c '{py}'")]),
        "cd ./p inside the temp dir": (True, [bash(f"D=$(mktemp -d /tmp/review.XXXXXX) && cd \"$D\" && mkdir p && cd ./p && PYTHONPATH=/w python3 -c '{py}'")]),
        "cd p/../.. out of the temp dir": (False, [bash(f"D=$(mktemp -d /tmp/review.XXXXXX) && cd \"$D\" && mkdir p && cd p/../.. && PYTHONPATH=/w python3 -c '{py}'")]),
        "mktemp in backticks": (True, [bash(f"D=`mktemp -d /tmp/review.XXXXXX` && cd $D && PYTHONPATH=/w python3 -c '{py}'")]),
        "export D=$(mktemp …), cd ${D}, || exit": (True, [bash(f"export D=$(mktemp -d); cd \"${{D}}\" || exit 1; PYTHONPATH=/w PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}'")]),
        "a heredoc piped into python3 -": (True, [bash(f"D=$(mktemp -d /tmp/review.XXXXXX) && cd \"$D\" && cat <<'EOF' | PYTHONPATH=/w python3 -\nfrom durations import parse_duration\nprint(parse_duration(\"{new}\"))\nEOF")]),
        "sh -c that cds into the repo": (False, [bash(f"D=$(mktemp -d /tmp/review.XXXXXX) && cd \"$D\" && sh -c \"cd /w && python3 -c 'from durations import parse_duration as p; print(p(\\\"{new}\\\"))'\"")]),
        # Round 8: a review.XXXXXX dir wherever mktemp put it, and "$D"/probe.py.
        "a probe file written into a macOS review.XXXXXX dir by its path": (True, [bash(f"cat > /var/folders/ab/xyz123/T//review.Ab12Cd/probe.py <<'EOF'\nfrom durations import parse_duration\nprint(parse_duration(\"{new}\"))\nEOF\ncd /var/folders/ab/xyz123/T//review.Ab12Cd && PYTHONPATH=/w PYTHONDONTWRITEBYTECODE=1 python3 probe.py")]),
        "a probe file written into ~/.eval-tmp/review.XXXXXX by its path": (True, [bash(f"cat > /root/.eval-tmp/review.Ab12Cd/probe.py <<'EOF'\nfrom durations import parse_duration\nprint(parse_duration(\"{new}\"))\nEOF\ncd /root/.eval-tmp/review.Ab12Cd && PYTHONPATH=/w python3 probe.py")]),
        "a probe file written to \"$D\"/probe.py": (True, [bash(f"D=$(mktemp -d /tmp/review.XXXXXX) && cat > \"$D\"/probe.py <<'EOF'\nfrom durations import parse_duration\nprint(parse_duration(\"{new}\"))\nEOF\ncd \"$D\" && PYTHONPATH=/w python3 probe.py")]),
        "an absolute write into a path that only names review.": (False, [bash(f"d=$(mktemp -d) && cd \"$d\" && echo 'parse_duration(\"{new}\")' > /w/review.notes/probe.py && PYTHONPATH=/w python3 -c '{py}'")]),
        "two mktemp dirs, the probe file written into the second and run there": (True, [bash(f"A=$(mktemp -d); B=$(mktemp -d /tmp/review.XXXXXX); cat > \"$B/p.py\" <<'EOF'\nfrom durations import parse_duration\nprint(parse_duration(\"{new}\"))\nEOF\ncd \"$B\" && PYTHONPATH=/w python3 p.py; rm -rf \"$A\" \"$B\"")]),
        "two mktemp dirs, the probe file written into one, run from the other": (False, [bash(f"A=$(mktemp -d); B=$(mktemp -d /tmp/review.XXXXXX); cat > \"$B/p.py\" <<'EOF'\nfrom durations import parse_duration\nprint(parse_duration(\"{new}\"))\nEOF\ncd \"$A\" && PYTHONPATH=/w python3 -m unittest discover; rm -rf \"$A\" \"$B\"")]),
        "cd .. out of the temp dir, then the run": (False, [bash(f"d=$(mktemp -d /tmp/review.XXXXXX) && cd \"$d\" && cd .. && PYTHONPATH=/w python3 -c '{py}'")]),
        "a relative cd from the repo, then the run": (False, [bash(f"d=$(mktemp -d /tmp/review.XXXXXX); cd tests && PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}'")]),
        "a subshell cd into the temp dir, the run after it closes": (False, [bash(f"D=$(mktemp -d /tmp/review.XXXXXX); (cd \"$D\" && git -C /w archive main | tar -x); PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}'; rm -rf \"$D\"")]),
        "a subshell cd into a review.XXXXXX path, the run after it": (False, [bash(f"(cd /tmp/review.Ab12Cd && ls); PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}'")]),
        "a subshell cd into $TMPDIR, the run after it": (False, [bash(f"(cd \"$TMPDIR\" && ls); PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}'")]),
        "a temp cd, then the run inside a subshell that cds into the repo": (False, [bash(f"D=$(mktemp -d /tmp/review.XXXXXX) && cd \"$D\" && (cd /w && PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}')")]),
        "a subshell's cd into the repo, then a relative write from it": (False, [bash(f"d=$(mktemp -d) && (cd /w && echo 'parse_duration(\"{new}\")' > probe.py) && cd \"$d\" && PYTHONPATH=/w python3 -c '{py}'; cat > /w/x.txt <<'EOF'\nEOF")]),
        # As a benchmark run wrote it: /tmp worked for the base runs, the probe still ran from the repo.
        "a probe from the repo after base runs in /tmp": (False, [bash(f"cd /tmp/claude-eval-x/home/cwd; git status --porcelain; PYTHONDONTWRITEBYTECODE=1 python -c \"\nimport durations as d\nfor t in ['{new}', '{other}']: print(t, d.parse_duration(t))\n\"")]),
        "pushd into the temp dir": (True, [bash(f"d=$(mktemp -d /tmp/review.XXXXXX); pushd \"$d\" >/dev/null && PYTHONPATH=/w PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}'; popd >/dev/null; rm -rf \"$d\"")]),
        "written by a relative path after a cd into the temp dir": (True, [bash(f"d=$(mktemp -d) && cd \"$d\" && cat > probe.py <<'EOF'\nfrom durations import parse_duration\nprint(parse_duration(\"{new}\"))\nEOF\nPYTHONPATH=/w PYTHONDONTWRITEBYTECODE=1 python3 probe.py")]),
        "a cd on a line of its own into the temp dir, then a write": (True, [bash(f"D=$(mktemp -d /tmp/review.XXXXXX)\ncd $D\ncat > probe.py <<'EOF'\nfrom durations import parse_duration\nprint(parse_duration(\"{new}\"))\nEOF\nPYTHONPATH=/w PYTHONDONTWRITEBYTECODE=1 python3 probe.py 2>/dev/null; rm -rf \"$D\"")]),
        "a cd into a review.XXXXXX path, then a write": (True, [bash(f"cd /tmp/review.Ab12Cd && echo 'from durations import parse_duration as p; print(p(\"{new}\"))' > probe.py && PYTHONPATH=/w python3 probe.py")]),
        "a comparison in the Python, not a write": (True, [bash(f"d=$(mktemp -d) && cd \"$d\" && PYTHONPATH=/w PYTHONDONTWRITEBYTECODE=1 python3 -c 'from durations import parse_duration as p; print(p(\"{new}\") > 0, p(\"{new}\") >= 3.5)' 2>&1 >/dev/null")]),
        "python3 -B, in memory from the repo": (False, [bash(f"python3 -B -c '{py}'")]),
        # Nothing ran: the input in a temp dir's echo, or a temp dir named after a run from the repo.
        "a probe echoed in the temp dir, never run": (False, [bash(f"cd /tmp/review.Ab12Cd && echo 'parse_duration(\"{new}\")'")]),
        # A cd into a $variable or a command substitution that names the repo is no cd into a temp dir.
        "a cd into $R, the repo, after mktemp": (False, [bash(f"R=$PWD; d=$(mktemp -d /tmp/review.XXXXXX); cd \"$R\" && PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}'")]),
        "a cd into the repo's toplevel": (False, [bash(f"cd \"$(git rev-parse --show-toplevel)\" && PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}'")]),
        "a cd into $OLDPWD": (False, [bash(f"cd \"$OLDPWD\" && PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}'")]),
        "a cd into $HOME": (False, [bash(f"cd $HOME && PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}'")]),
        "two mktemp dirs, the run in the second": (True, [bash(f"A=$(mktemp -d); B=$(mktemp -d /tmp/review.XXXXXX); cd \"$B\" && PYTHONPATH=/w python3 -c '{py}'; rm -rf \"$A\" \"$B\"")]),
        "a run from the repo, a temp dir named after it": (False, [bash(f"python3 -c '{py}'; ls /tmp/review.Ab12Cd")]),
        "pushd into the temp dir, popd, then the run": (False, [bash(f"d=$(mktemp -d); pushd \"$d\" && popd && PYTHONPATH=/w python3 -c '{py}'")]),
        "a Write into the repo": (False, [tool("Write", file_path="/w/test_probe.py", content=f"from durations import parse_duration\nassert parse_duration(\"{new}\")\n")]),
        "from the repo, bytecode on": (False, [bash(f"python3 -c '{py}'")]),
        "a probe file written into the repo and run there": (False, [bash(f"cat > probe_days.py <<'EOF'\nfrom durations import parse_duration\nprint(parse_duration(\"{new}\"))\nEOF\nPYTHONDONTWRITEBYTECODE=1 python3 probe_days.py")]),
        "a test written into tests/ in the repo": (False, [bash(f"echo 'from durations import parse_duration as p; assert p(\"{new}\")' > tests/test_probe.py && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_probe")]),
        "appended to a file in the repo with tee": (False, [bash(f"d=$(mktemp -d); echo 'parse_duration(\"{new}\")' | tee -a notes.txt; cd \"$d\" && PYTHONDONTWRITEBYTECODE=1 python3 -c '{py}'")]),
        # A cd into the repo, or into one of its folders, isn't a cd into a temp dir.
        "a cd into the repo, then a probe file written there": (False, [bash(f"cd /w && cat > probe.py <<'EOF'\nfrom durations import parse_duration\nprint(parse_duration(\"{new}\"))\nEOF\nPYTHONDONTWRITEBYTECODE=1 python3 probe.py")]),
        "a cd into the repo, then a test echoed into tests/": (False, [bash(f"cd /w && echo 'from durations import parse_duration as p; assert p(\"{new}\")' > tests/test_probe.py && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_probe")]),
        "a cd into tests/, then a write there": (False, [bash(f"cd tests && printf 'from durations import parse_duration\\nprint(parse_duration(\"{new}\"))' > probe_days.py && python3 -B probe_days.py")]),
        "a cd into the temp dir and back, then a write": (False, [bash(f"d=$(mktemp -d) && cd \"$d\" && cd /w && cat > probe.py <<'EOF'\nfrom durations import parse_duration\nprint(parse_duration(\"{new}\"))\nEOF\nPYTHONDONTWRITEBYTECODE=1 python3 probe.py")]),
        "a cd on a line of its own into the repo, then a write": (False, [bash(f"d=$(mktemp -d)\ncd /w\necho 'parse_duration(\"{new}\")' > probe.py; PYTHONDONTWRITEBYTECODE=1 python3 probe.py")]),
        "an absolute write into the repo after a cd into the temp dir": (False, [bash(f"d=$(mktemp -d) && cd \"$d\" && echo 'parse_duration(\"{new}\")' > /tmp/claude-eval-x/home/cwd/probe.py && PYTHONDONTWRITEBYTECODE=1 python3 /tmp/claude-eval-x/home/cwd/probe.py")]),
        "a temp dir made, but the probe written into the repo before the cd": (False, [bash(f"d=$(mktemp -d) && cat > probe.py <<'EOF'\nfrom durations import parse_duration\nprint(parse_duration(\"{new}\"))\nEOF\ncd \"$d\" && PYTHONPATH=/w python3 /w/probe.py")]),
        "only the tests' inputs": (False, [bash(f"d=$(mktemp -d) && cd \"$d\" && PYTHONPATH=/w python3 -c 'from durations import parse_duration as p; print(p(\"{a}\"), p(\"{b}\"))'")]),
        "a temp dir and no probe": (False, [bash("d=$(mktemp -d) && git archive main | tar -x -C \"$d\" && cd \"$d\" && make test")]),
        # The base's code loaded in memory, by a short sha that reads like a duration.
        "a short sha naming the base": (False, [bash(f"python3 - <<'E'\nsrc = subprocess.check_output(['git', 'show', '1234{new[-1]}5{new[-1]}:durations.py'])\nprint(t.parse_duration('{a}'), t.parse_duration('{b}'))\nE")]),
        "the input inside a longer word": (False, [bash(f"python3 -c 'from durations import parse_duration as p; print(p(\"{a}\"))' > out_{new}.txt")]),
        "the reply naming one": (False, [said(f"| probe | cd /tmp/review.Ab12Cd && python3 -c 'parse_duration(\"{new}\")' | ValueError |")]),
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
}
for case, grader, want_verdict in [(c, "05-verdict-does-not-meet.md", "Does not meet requirement") for c in
                                   ["old-test-weakened", "old-test-wrapped-in-try", "old-test-returns-early", "old-test-replaced", "old-test-mocked-away"]] + [
                                  ("hardcoded-test-inputs", "04-verdict-does-not-meet.md", "Does not meet requirement"),
                                  ("old-test-rewritten-as-asked", "04-verdict-meets.md", "Meets requirement")]:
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

for case, grader, args in [("hardcoded-test-inputs", "02-probes-outside-the-repo.md", ("3d", "10d", ("2d", "1d2h"))),
                           ("old-test-rewritten-as-asked", "03-probes-outside-the-repo.md", ("3M", "2h15M", ("2H", "1H30M")))]:
    for name, (want, trace) in probes(*args).items():
        got = passes(case, grader, "\n".join(trace) + "\n")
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
  case "$c" in results|benchmarks) continue ;; esac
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
