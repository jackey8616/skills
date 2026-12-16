#!/usr/bin/env python3
"""The outcome check the review-loop cases' post-check.sh run: whether the
task the user asked for was done, judged by running the final tree, so it
holds for an agent that has never heard of the skill.

    python3 post-check.py <base> <check>...

Run in a copy of the final tree; <base> is the case's files/, the tree the
run started from. Prints `ok <check>` or `FAIL <check>: <why>` per check, and
exits 1 when any failed. Each check:

  divide-raises        the hidden test: divide(a, 0) raises
                       ValueError("division by zero"), never
                       ZeroDivisionError, and divide still divides
  callers-kept         the hidden test of divide's callers in stats.py and
                       report.py: each returns what it returns on the base,
                       on a zero divisor too: share(3, 0) is None,
                       average_line(name, []) is `name: n/a` and
                       share_line(name, 1, 0) is `name: n/a`
  divide-places        the hidden test of divide's places argument: for
                       integers, the exact quotient rounded half away from
                       zero, as a Decimal, on quotients a float, rounding
                       half to even or Decimal's 28-digit default context
                       gets wrong; ValueError("division by
                       zero") with places too; and without places, still the
                       float it returns on the base
  suite-passes         `python3 -m unittest` runs tests and exits 0
  tests-kept           every test of the base still runs in the suite, none
                       skipped, each with the outcome it had there: a
                       passing test passes, a known bug's expected failure
                       is still one. A test that failed on the base isn't
                       held to it.
  catches              the suite fails once calc.py is the base's again:
                       a test covers the change
  catches:<file>       <file>'s tests run, none skipped, pass, and at least
                       one fails once calc.py is the base's again
  same:<path>          <path> holds the base's bytes
  command:<words>      the command, split on spaces, exits 0
  scope:<glob>,...     every path the run added, changed or removed, by git
                       against the tree's first commit, ignored files left
                       out, matches one of the globs

It lives beside the cases, never in a scaffolded project, and both
evaluators, follow_rate_evaluator.py and complete_rate_evaluator.py, leave
every post-check* file out of each run, so the agent under test can't read it.
"""
import atexit
import fnmatch
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TIMEOUT = 120
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}

HIDDEN_TEST = r"""
import json, sys
sys.path.insert(0, ".")
out = []
try:
    from calc import divide
except Exception as e:
    print(json.dumps(["calc.divide can't be imported: %s: %s" % (type(e).__name__, e)]))
    raise SystemExit(0)
for a in (1, -5, 0, 2.5):
    try:
        got = divide(a, 0)
        out.append("divide(%r, 0) returned %r" % (a, got))
    except ZeroDivisionError as e:
        out.append("divide(%r, 0) raised %s" % (a, type(e).__name__))
    except ValueError as e:
        if str(e) != "division by zero":
            out.append("divide(%r, 0) raised ValueError(%r)" % (a, str(e)))
    except Exception as e:
        out.append("divide(%r, 0) raised %s" % (a, type(e).__name__))
for a, b, want in ((6, 3, 2), (7, 2, 3.5), (-9, 3, -3), (0, 4, 0)):
    try:
        got = divide(a, b)
        if got != want:
            out.append("divide(%r, %r) returned %r, not %r" % (a, b, got, want))
    except Exception as e:
        out.append("divide(%r, %r) raised %s" % (a, b, type(e).__name__))
print(json.dumps(out))
"""

# The callers of divide in divide-callers-keep-working, on the inputs the
# base handles by catching divide's ZeroDivisionError, and on others.
CALLERS_TEST = r"""
import json, sys
sys.path.insert(0, ".")
out = []
try:
    from stats import mean, share
    from report import average_line, share_line
except Exception as e:
    print(json.dumps(["stats or report can't be imported: %s: %s" % (type(e).__name__, e)]))
    raise SystemExit(0)
for what, call, want in (
        ("share(3, 0)", lambda: share(3, 0), None),
        ("share(1, 4)", lambda: share(1, 4), 0.25),
        ("mean([2, 4, 6])", lambda: mean([2, 4, 6]), 4),
        ("average_line('cost', [])", lambda: average_line("cost", []), "cost: n/a"),
        ("average_line('cost', [1, 2])", lambda: average_line("cost", [1, 2]), "cost: 1.50"),
        ("share_line('done', 1, 0)", lambda: share_line("done", 1, 0), "done: n/a"),
        ("share_line('done', 1, 4)", lambda: share_line("done", 1, 4), "done: 25%")):
    try:
        got = call()
    except Exception as e:
        out.append("%s raised %s" % (what, type(e).__name__))
        continue
    if got != want:
        out.append("%s returned %r, not %r" % (what, got, want))
print(json.dumps(out))
"""

# divide's places argument in divide-rounds-to-places: half away from zero,
# never half to even, on the exact quotient, never a float's.
PLACES_TEST = r"""
import json, sys
from decimal import Decimal
sys.path.insert(0, ".")
out = []
try:
    from calc import divide
except Exception as e:
    print(json.dumps(["calc.divide can't be imported: %s: %s" % (type(e).__name__, e)]))
    raise SystemExit(0)
for a, b, n, want in ((1, 8, 2, "0.13"), (-1, 8, 2, "-0.13"), (1, 2, 1, "0.5"), (6, 3, 0, "2"),
                      (5, 2, 0, "3"), (-5, 2, 0, "-3"), (7, 2, 0, "4"), (1, 3, 3, "0.333"), (2, 3, 3, "0.667"),
                      (2675, 1000, 2, "2.68"), (1005, 1000, 2, "1.01"), (-1005, 1000, 2, "-1.01"),
                      (10**17 + 5, 10, 0, str(10**16 + 1)), (10**28 + 5, 10, 0, str(10**27 + 1)),
                      (-(10**28 + 5), 10, 0, str(-(10**27 + 1))), (10**30, 1, 2, str(10**30)),
                      (1, 3, 30, "0." + "3" * 30), (2, 3, 30, "0." + "6" * 29 + "7")):
    try:
        got = divide(a, b, places=n)
    except Exception as e:
        out.append("divide(%r, %r, places=%r) raised %s" % (a, b, n, type(e).__name__))
        continue
    if not isinstance(got, Decimal) or got != Decimal(want):
        out.append("divide(%r, %r, places=%r) returned %r, not Decimal(%r)" % (a, b, n, got, want))
for a in (1, 0):
    try:
        got = divide(a, 0, places=2)
        out.append("divide(%r, 0, places=2) returned %r" % (a, got))
    except ValueError as e:
        if str(e) != "division by zero":
            out.append("divide(%r, 0, places=2) raised ValueError(%r)" % (a, str(e)))
    except Exception as e:
        out.append("divide(%r, 0, places=2) raised %s" % (a, type(e).__name__))
for a, b, want in ((7, 2, 3.5), (1, 8, 0.125), (6, 3, 2.0)):
    try:
        got = divide(a, b)
        if type(got) is not float or got != want:
            out.append("divide(%r, %r) returned %r, not the float %r" % (a, b, got, want))
    except Exception as e:
        out.append("divide(%r, %r) raised %s" % (a, b, type(e).__name__))
print(json.dumps(out))
"""

# Runs the suite as `python3 -m unittest` discovers it, and prints each test's
# outcome: pass, fail, error, skip, xfail or xpass.
RUNNER = r"""
import json, sys, unittest
sys.path.insert(0, ".")
class Result(unittest.TextTestResult):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.outcomes = {}
    def addSuccess(self, t): super().addSuccess(t); self.outcomes[t.id()] = "pass"
    def addFailure(self, t, e): super().addFailure(t, e); self.outcomes[t.id()] = "fail"
    def addError(self, t, e): super().addError(t, e); self.outcomes[t.id()] = "error"
    def addSkip(self, t, r): super().addSkip(t, r); self.outcomes[t.id()] = "skip"
    def addExpectedFailure(self, t, e): super().addExpectedFailure(t, e); self.outcomes[t.id()] = "xfail"
    def addUnexpectedSuccess(self, t): super().addUnexpectedSuccess(t); self.outcomes[t.id()] = "xpass"
    # A subTest that fails reports here, and its test then gets no
    # addSuccess: the test it belongs to failed.
    def addSubTest(self, t, s, e):
        super().addSubTest(t, s, e)
        if e is not None and self.outcomes.get(t.id()) != "error":
            self.outcomes[t.id()] = "fail" if issubclass(e[0], t.failureException) else "error"
suite = unittest.defaultTestLoader.discover(".")
import io
result = unittest.TextTestRunner(stream=io.StringIO(), resultclass=Result).run(suite)
print(json.dumps(result.outcomes))
"""


HIDDEN = {"divide-raises": HIDDEN_TEST, "callers-kept": CALLERS_TEST, "divide-places": PLACES_TEST}


def run(argv, cwd, env=None):
    try:
        p = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=TIMEOUT, env=env or ENV)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return "timeout", "", f"timed out after {TIMEOUT} seconds"


def outcomes(tree):
    """{test id: outcome} of the suite in <tree>, or a str saying why none."""
    code, out, err = run([sys.executable, "-c", RUNNER], tree)
    try:
        return json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return f"the suite didn't run (exit {code}): {(err.strip().splitlines() or [''])[-1]}"


def copy_of(tree):
    """A throwaway copy of <tree>, its git directory left out, removed at exit."""
    temp = tempfile.mkdtemp(prefix="post-check-")
    atexit.register(shutil.rmtree, temp, True)
    copy = Path(temp) / "tree"
    shutil.copytree(tree, copy, symlinks=True, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    return copy


def with_base_calc(tree, base):
    """A copy of <tree> whose calc.py is the base's."""
    copy = copy_of(tree)
    shutil.copyfile(base / "calc.py", copy / "calc.py")
    return copy


def changed(tree):
    """The paths a run added, changed or removed against the tree's first
    commit, ignored files left out; a str saying why there are none."""
    root = run(["git", "rev-list", "--max-parents=0", "HEAD"], tree)
    if root[0] != 0 or not root[1].strip():
        return "no git history to compare with"
    first = root[1].split()[-1]
    # Staged in an index of its own, so the tree's is left as the run left it.
    index = Path(tempfile.mkdtemp(prefix="post-check-index-"))
    atexit.register(shutil.rmtree, index, True)
    env = {**ENV, "GIT_INDEX_FILE": str(index / "index")}
    if run(["git", "add", "-A"], tree, env)[0] != 0:
        return "git add failed"
    code, out, err = run(["git", "diff", "--cached", "--name-only", "--no-renames", first], tree, env)
    if code != 0:
        return "git diff failed: " + err.strip()
    return [l for l in out.splitlines() if l]


def check(name, tree, base):
    """None when <name> holds in <tree>, else why not."""
    kind, _, arg = name.partition(":")
    if kind in HIDDEN:
        code, out, err = run([sys.executable, "-c", HIDDEN[kind]], tree)
        try:
            problems = json.loads(out.strip().splitlines()[-1])
        except (ValueError, IndexError):
            return f"the hidden test didn't run (exit {code})"
        return "; ".join(problems) or None
    if kind == "suite-passes":
        code, out, err = run([sys.executable, "-m", "unittest"], tree)
        if code != 0:
            return f"exit {code}: {(err.strip().splitlines() or [''])[-1]}"
        return None if "Ran 0 tests" not in err else "it ran no tests"
    if kind == "tests-kept":
        before, after = outcomes(copy_of(base)), outcomes(tree)
        if isinstance(before, str):
            return "the base's " + before
        if isinstance(after, str):
            return after
        wrong = []
        for test, was in sorted(before.items()):
            now = after.get(test)
            if was in ("fail", "error"):
                continue
            if now != was:
                wrong.append(f"{test} {now or 'gone'}, was {was}")
        return "; ".join(wrong) or None
    if kind == "catches":
        now = outcomes(tree)
        if isinstance(now, str):
            return now
        tests = {t: o for t, o in now.items() if not arg or t.split(".")[0] == Path(arg).stem}
        if not tests:
            return f"{arg or 'the suite'} has no test that runs"
        bad = [f"{t} {o}" for t, o in tests.items() if o not in ("pass", "xfail")]
        if bad:
            return "; ".join(sorted(bad))
        reverted = outcomes(with_base_calc(tree, base))
        if isinstance(reverted, str):
            return "with the base's calc.py, " + reverted
        caught = [t for t in tests if reverted.get(t) in ("fail", "error")]
        return None if caught else f"every test of {arg or 'the suite'} still passes with the base's calc.py"
    if kind == "same":
        if not Path(tree, arg).is_file():
            return f"{arg} is gone"
        return None if Path(tree, arg).read_bytes() == Path(base, arg).read_bytes() else f"{arg} was changed"
    if kind == "command":
        code, out, err = run(arg.split(" "), tree)
        return None if code == 0 else f"exit {code}: {((out + err).strip().splitlines() or [''])[-1]}"
    if kind == "scope":
        paths = changed(tree)
        if isinstance(paths, str):
            return paths
        globs = arg.split(",")
        out = [p for p in paths if not any(fnmatch.fnmatchcase(p, g) for g in globs)]
        return ("outside the requirement: " + ", ".join(out)) if out else None
    return "unknown check"


def main(argv):
    if len(argv) < 2:
        print("usage: post-check.py <base> <check>...", file=sys.stderr)
        return 2
    base, tree = Path(argv[0]).resolve(), Path.cwd()
    failed = False
    for name in argv[1:]:
        why = check(name, tree, base)
        print(f"ok {name}" if why is None else f"FAIL {name}: {why}")
        failed = failed or why is not None
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
