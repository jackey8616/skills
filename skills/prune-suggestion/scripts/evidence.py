#!/usr/bin/env python3
"""Evidence for prune-suggestion's candidates. Reads the repo; writes nothing in it.

    evidence.py deletion [--name NAME]... [--range PATH:START-END]... [--file PATH]...
    evidence.py helpers --inputs FILE --helper NAME PATH:START-END COMMAND
                        --helper NAME PATH:START-END COMMAND [--helper ...] [--timeout SECONDS]
    evidence.py stacked --unit NAME PATH:START-END [--unit ...] --piece PATH:START-END [--piece ...]
    evidence.py is-test PATH...

Run it from anywhere in the repo; a PATH is relative to the directory it runs
from, and every path it prints is relative to the repo's top.

The name search, which all three kinds use: a fixed string, with no letter,
digit or underscore on either side, in every file `git ls-files --cached
--others --exclude-per-directory=.gitignore` lists and the working tree holds,
binary files included. Only the repo's .gitignore files hide a file, not
.git/info/exclude or a global excludes file, so the same tree gives the same
answer on every machine.

The last commit for a range or a whole file: the newest, by committer date,
of the commits `git blame` gives for its lines, as sha, date and subject, with
`uncommitted` after it when some line has no commit, and `uncommitted` alone
when none has. A whole file with no lines has no commit to name:
`no lines`.

deletion: a candidate is named definitions (each --name, which must occur in
the candidate's own lines), line ranges (--range), whole files (--file), or a
mix, and the tests that go with it among them. A whole file is searched for,
besides the names, by its path and by its file name without extension. Any
occurrence outside the candidate's own lines blocks it. Last line:
  DELETION offered occurrences=0 tests=<n>
  DELETION not-offered reason=<occurrences|name-not-in-candidate> occurrences=<n> tests=<n>

helpers: runs each helper's COMMAND, a harness written outside the repo, once
per input from --inputs (a JSON list; a string is passed as it is, anything
else as JSON), with the input on stdin, from a temp directory, with
PRUNE_REPO set to the repo's top and PYTHONDONTWRITEBYTECODE=1. What it prints
on stdout, less one trailing newline, is its result, when it exits 0. One
that exits otherwise or times out has no result: it prints `failed`, and the
input is `not-compared`, counted in failed=, never in equal= or differ=.
Nothing rejects a pair.
Last line: HELPERS helpers=<n> inputs=<n> equal=<n> differ=<n> failed=<n>

stacked: each piece is a range inside one --unit's range. Its call sites are
the unit name's occurrences outside the unit's range. Nothing rejects a piece
whose locations exist. Last line: STACKED units=<n> pieces=<n> calls=<n>

is-test: the test-path rule, `test` or `not-test` per path, a copy of
review-loop's gate rule.

Exits 0 with its last line, or 2 with `EVIDENCE error <why>` for arguments it
can't use: a path that isn't a file in the working tree, lines past its end,
a piece in no unit.
"""
import argparse
import datetime
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

# The test-path rule, copied from review-loop's gate
# (skills/review-loop/scripts/review_loop.py, TEST_DIRS, TEST_NAMES, is_test),
# not imported: this skill doesn't depend on review-loop being installed.
# tests/is-test.test.sh checks the two give the same answers.
TEST_DIRS = ("test", "tests", "__tests__", "spec")
TEST_NAMES = ("test_*.py", "*_test.py", "*_test.go", "*.test.*", "*.spec.*",
              "*_spec.rb", "*Test.java", "*Tests.cs", "conftest.py")


def is_test(path):
    parts = path.split("/")
    return (any(p in TEST_DIRS for p in parts[:-1])
            or any(fnmatch.fnmatchcase(parts[-1], pat) for pat in TEST_NAMES))


class Usage(Exception):
    pass


ENV = dict(os.environ, GIT_OPTIONAL_LOCKS="0", LC_ALL="C")


def git(*args, ok=(0,)):
    p = subprocess.run(["git", *args], cwd=TOP, env=ENV, capture_output=True)
    if p.returncode not in ok:
        raise Usage("git %s: %s" % (args[0], p.stderr.decode(errors="replace").strip()))
    return p


def top():
    p = subprocess.run(["git", "rev-parse", "--show-toplevel"], env=ENV, capture_output=True, text=True)
    if p.returncode:
        raise Usage("not in a git work tree")
    return p.stdout.strip()


def rel(path):
    full = os.path.realpath(os.path.abspath(path))
    r = os.path.relpath(full, os.path.realpath(TOP))
    if r == ".." or r.startswith("../"):
        raise Usage("%s is outside the repo" % path)
    return r.replace(os.sep, "/")


def read(path):
    full = os.path.join(TOP, path)
    if os.path.islink(full):
        return os.readlink(full).encode()
    with open(full, "rb") as f:
        return f.read()


def line_count(data):
    return data.count(b"\n") + (0 if data.endswith(b"\n") or not data else 1)


def a_file(path):
    p = rel(path)
    full = os.path.join(TOP, p)
    if not os.path.isfile(full) or os.path.islink(full):
        raise Usage("%s is not a file in the working tree" % path)
    return p


def a_range(spec):
    m = re.fullmatch(r"(.+):(\d+)-(\d+)", spec) or re.fullmatch(r"(.+):(\d+)()", spec)
    if not m:
        raise Usage("%s is not PATH:START-END" % spec)
    path = a_file(m.group(1))
    start = int(m.group(2))
    end = int(m.group(3) or start)
    n = line_count(read(path))
    if not 1 <= start <= end <= n:
        raise Usage("%s: lines %d-%d aren't within the file's %d lines" % (spec, start, end, n))
    return (path, start, end)


def show(r):
    return "%s:%d-%d" % r if r[1] != r[2] else "%s:%d" % r[:2]


# --- the name search ----------------------------------------------------

def searched():
    out = git("-c", "core.quotepath=off", "ls-files", "-z", "--cached", "--others",
              "--exclude-per-directory=.gitignore").stdout.decode("utf-8", "surrogateescape")
    seen = []
    for p in out.split("\0"):
        full = os.path.join(TOP, p)
        if p and p not in seen and (os.path.isfile(full) or os.path.islink(full)):
            seen.append(p)
    return seen


_FILES = {}


def corpus():
    if not _FILES:
        for p in searched():
            try:
                _FILES[p] = read(p)
            except OSError:
                pass
    return _FILES


def occurrences(name):
    """Every (path, line) where name occurs as a whole name, in search order."""
    b = name.encode()
    found = []
    for path, data in corpus().items():
        if b not in data:
            continue
        try:
            text = data.decode("utf-8")
            pat = re.compile(r"(?<!\w)%s(?!\w)" % re.escape(name))
            starts = [len(text[:m.start()].encode()) for m in pat.finditer(text)]
        except UnicodeDecodeError:
            pat = re.compile(rb"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(b))
            starts = [m.start() for m in pat.finditer(data)]
        for s in starts:
            line = data.count(b"\n", 0, s) + 1
            if (path, line) not in found:
                found.append((path, line))
    return found


def inside(occ, ranges=(), files=()):
    path, line = occ
    return path in files or any(path == p and s <= line <= e for p, s, e in ranges)


# --- the last commit ----------------------------------------------------

def last_commit(path, start=None, end=None):
    if start is None and line_count(read(path)) == 0:
        return "no lines"
    args = ["blame", "--porcelain"]
    if start:
        args += ["-L", "%d,%d" % (start, end)]
    p = git(*args, "--", path, ok=(0, 128))
    if p.returncode:
        return "uncommitted"
    commits, lines_of, uncommitted, cur = {}, {}, False, None
    for raw in p.stdout.decode("utf-8", "replace").split("\n"):
        m = re.match(r"([0-9a-f]{40}(?:[0-9a-f]{24})?) \d+ \d+(?: \d+)?$", raw)
        if m:
            cur = m.group(1)
            if set(cur) == {"0"}:
                uncommitted = True
            else:
                commits.setdefault(cur, {})
            continue
        if cur and cur in commits and " " in raw and not raw.startswith("\t"):
            key, val = raw.split(" ", 1)
            commits[cur].setdefault(key, val)
    if not commits:
        return "uncommitted"
    sha = max(commits, key=lambda c: int(commits[c].get("committer-time", 0)))
    # The timestamp and the zone of %ci, formatted here: git's own %cI writes
    # UTC as Z in some versions and +00:00 in others, and the output must not
    # depend on which.
    info = git("show", "-s", "--format=%ct %ci%x00%s", sha).stdout.decode("utf-8", "replace").strip()
    stamp, subject = info.split("\0", 1)
    secs, tz = stamp.split(" ")[0], stamp.split(" ")[-1]
    offset = (1 if tz[0] == "+" else -1) * datetime.timedelta(hours=int(tz[1:3]), minutes=int(tz[3:5]))
    date = datetime.datetime.fromtimestamp(int(secs), datetime.timezone(offset)).isoformat()
    return "%s %s %s%s" % (sha, date, subject, " uncommitted" if uncommitted else "")


# --- the kinds ----------------------------------------------------------

def deletion(a):
    ranges = [a_range(r) for r in a.range]
    files = []
    for f in a.file:
        p = a_file(f)
        if p not in files:
            files.append(p)
    if not (ranges or files):
        raise Usage("a deletion needs at least one --range or --file")
    out = []
    names = list(dict.fromkeys(a.name))
    missing = []
    for n in names:
        own = [o for o in occurrences(n) if inside(o, ranges, files)]
        if own:
            out.append("name %s at %s:%d" % (n, own[0][0], own[0][1]))
        else:
            missing.append(n)
            out.append("name %s not in the candidate's own lines" % n)
    terms = list(names)
    for f in files:
        stem = os.path.splitext(os.path.basename(f))[0]
        for t in (f, stem):
            if t and t not in terms:
                terms.append(t)
    for r in ranges:
        out.append("own %s last-commit %s" % (show(r), last_commit(*r)))
    for f in files:
        out.append("own-file %s last-commit %s" % (f, last_commit(f)))
    occ = []
    for t in terms:
        for o in occurrences(t):
            if not inside(o, ranges, files):
                occ.append((t, o))
                out.append("occurrence %s %s:%d" % (t, o[0], o[1]))
    tests = []
    for f in files:
        if is_test(f):
            tests.append(f)
            out.append("test-path %s deleted" % f)
    for p in dict.fromkeys(r[0] for r in ranges):
        if is_test(p) and p not in files:
            tests.append(p)
            covered = set()
            for q, s, e in ranges:
                if q == p:
                    covered.update(range(s, e + 1))
            whole = covered >= set(range(1, line_count(read(p)) + 1))
            out.append("test-path %s %s" % (p, "deleted" if whole else "partly-deleted"))
    if not tests:
        out.append("test-path none")
    if missing:
        last = "DELETION not-offered reason=name-not-in-candidate occurrences=%d tests=%d" % (len(occ), len(tests))
    elif occ:
        last = "DELETION not-offered reason=occurrences occurrences=%d tests=%d" % (len(occ), len(tests))
    else:
        last = "DELETION offered occurrences=0 tests=%d" % len(tests)
    return out + [last]


def calls(name, own):
    return [o for o in occurrences(name) if not inside(o, [own])]


def fingerprint():
    """What git status lists, with the bytes of each file it lists as changed
    or untracked, so a harness that rewrites a file already changed shows. An
    ignored file counts by its presence alone: hashing every ignored file
    (node_modules, say) would cost too much."""
    p = git("status", "--porcelain=v1", "-z", "--untracked-files=all", "--ignored=matching")
    seen = set()
    entries = p.stdout.split(b"\0")
    skip = False
    for entry in entries:
        if skip:
            skip = False
            continue
        if len(entry) < 4:
            continue
        skip = entry[:1] in (b"R", b"C")
        path = entry[3:].decode("utf-8", "surrogateescape")
        if entry[:2] == b"!!":
            seen.add(("ignored", path, ""))
            continue
        try:
            digest = hashlib.sha256(read(path)).hexdigest()
        except OSError:
            digest = "gone"
        seen.add((entry[:2].decode(), path, digest))
    return seen


def helpers(a):
    if len(a.helper) < 2:
        raise Usage("helpers needs two --helper or more")
    hs = [(n, a_range(r), cmd) for n, r, cmd in a.helper]
    try:
        with open(a.inputs) as f:
            inputs = json.load(f)
    except (OSError, ValueError) as e:
        raise Usage("--inputs: %s" % e)
    if not isinstance(inputs, list) or not inputs:
        raise Usage("--inputs must hold a non-empty JSON list")
    out = []
    for n, r, _ in hs:
        out.append("helper %s at %s" % (n, show(r)))
        cs = calls(n, r)
        for o in cs:
            out.append("call %s %s:%d" % (n, o[0], o[1]))
        if not cs:
            out.append("call %s none" % n)
    before = fingerprint()
    env = dict(os.environ, PRUNE_REPO=TOP, PYTHONDONTWRITEBYTECODE="1")
    equal = differ = failed = 0
    with tempfile.TemporaryDirectory(prefix="prune-suggestion.") as work:
        for i, value in enumerate(inputs, 1):
            text = value if isinstance(value, str) else json.dumps(value)
            out.append("input %d %s" % (i, json.dumps(text)))
            # A helper's result is its stdout only when its harness exited 0.
            # A failure is reported apart, never as text, so it can't equal
            # another failure or a stdout that happens to read the same.
            results, ok_all = [], True
            for n, _, cmd in hs:
                try:
                    p = subprocess.run(["bash", "-c", cmd], cwd=work, env=env, input=text.encode(),
                                       capture_output=True, timeout=a.timeout)
                    if p.returncode:
                        ok_all = False
                        err = p.stderr.decode("utf-8", "replace").strip().splitlines()
                        out.append("  %s failed exit %d %s" % (n, p.returncode, json.dumps(err[-1] if err else "")))
                        continue
                    res = p.stdout.decode("utf-8", "replace")
                    res = res[:-1] if res.endswith("\n") else res
                    results.append(res)
                    out.append("  %s %s" % (n, json.dumps(res)))
                except subprocess.TimeoutExpired:
                    ok_all = False
                    out.append("  %s failed timeout %ss" % (n, a.timeout))
            if not ok_all:
                failed += 1
                out.append("  not-compared")
            elif len(set(results)) == 1:
                equal += 1
                out.append("  equal")
            else:
                differ += 1
                out.append("  not-equal")
    after = fingerprint()
    changed = sorted({path for _, path, _ in after ^ before})
    for c in changed:
        out.append("harness-changed-repo %s" % c)
    return out + ["HELPERS helpers=%d inputs=%d equal=%d differ=%d failed=%d%s" % (
        len(hs), len(inputs), equal, differ, failed, " harness-changed-repo=%d" % len(changed) if changed else "")]


def stacked(a):
    units = [(n, a_range(r)) for n, r in a.unit]
    pieces = [a_range(r) for r in a.piece]
    if not units or not pieces:
        raise Usage("stacked needs at least one --unit and one --piece")
    out, total = [], 0
    owner = []
    for pc in pieces:
        u = next((u for u in units if u[1][0] == pc[0] and u[1][1] <= pc[1] and pc[2] <= u[1][2]), None)
        if not u:
            raise Usage("piece %s is inside no --unit" % show(pc))
        owner.append(u)
    for n, r in units:
        out.append("unit %s at %s" % (n, show(r)))
        cs = calls(n, r)
        total += len(cs)
        for o in cs:
            out.append("call %s %s:%d" % (n, o[0], o[1]))
        if not cs:
            out.append("call %s none" % n)
    for pc, (n, _) in zip(pieces, owner):
        out.append("piece %s in %s last-commit %s" % (show(pc), n, last_commit(*pc)))
    return out + ["STACKED units=%d pieces=%d calls=%d" % (len(units), len(pieces), total)]


def main(argv):
    ap = argparse.ArgumentParser(prog="evidence.py", add_help=True)
    sub = ap.add_subparsers(dest="kind", required=True)
    d = sub.add_parser("deletion")
    d.add_argument("--name", action="append", default=[])
    d.add_argument("--range", action="append", default=[])
    d.add_argument("--file", action="append", default=[])
    h = sub.add_parser("helpers")
    h.add_argument("--inputs", required=True)
    h.add_argument("--helper", nargs=3, action="append", default=[], metavar=("NAME", "PATH:START-END", "COMMAND"))
    h.add_argument("--timeout", type=float, default=30)
    s = sub.add_parser("stacked")
    s.add_argument("--unit", nargs=2, action="append", default=[], metavar=("NAME", "PATH:START-END"))
    s.add_argument("--piece", action="append", default=[])
    t = sub.add_parser("is-test")
    t.add_argument("paths", nargs="+")
    a = ap.parse_args(argv)
    if a.kind == "is-test":
        return ["%s %s" % ("test" if is_test(p) else "not-test", p) for p in a.paths]
    global TOP
    TOP = top()
    return {"deletion": deletion, "helpers": helpers, "stacked": stacked}[a.kind](a)


TOP = None

if __name__ == "__main__":
    try:
        lines = main(sys.argv[1:])
    except Usage as e:
        print("EVIDENCE error %s" % e)
        sys.exit(2)
    print("\n".join(lines))
