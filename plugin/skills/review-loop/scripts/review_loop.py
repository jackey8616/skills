#!/usr/bin/env python3
"""The record lock.sh, gate.sh, report.sh, verdict.sh and verify.sh keep for review-loop.

    python3 review_loop.py lock (--issue <url|n> | --pr <url|n> | --base-file <path> | --text-file <path>) [--base <rev>] [--max-rounds <n>]
    python3 review_loop.py gate [--reviewer claude|codex] [--notes <file>]
    python3 review_loop.py gate --check --base <rev> [--requirement <path>]
    python3 review_loop.py gate --version
    python3 review_loop.py report < <report file>
    python3 review_loop.py verdict
    python3 review_loop.py verify [--report]

Each works on the repo's current run, in a directory outside the working tree
and .git/: $REVIEW_LOOP_HOME, else ${TMPDIR:-/tmp}/review-loop, then one
directory per repo, keyed by a hash of its top-level path, holding one
directory per run and `current`, the name of the current one. A run holds
lock.json, requirement.md, state.json, ledger.sha256, checks.txt when the
base lists checks, protected.txt when it protects paths, scripts/ with a copy
of the scripts that locked it, and round-<n>/ with gate.json, prompt.md,
report.md and checks/<name>.log. `gate --check` reads no run: it judges the
working tree by the rules at a base, and writes only in a temp directory.
`verify --report` prints what the run's files hold, for the user, and
writes nothing.

The last line each prints is one status line; SKILL.md lists them. Only `lock`
touches the network: `gh api` REST calls, and the same calls over HTTPS with
urllib when gh can't run or fails (Fetch says how), for --issue and --pr;
--base-file reads a file the user committed from the base, with git alone.
`gate` runs the project's own checks, locked from the base, which may. Nothing here writes inside the
working tree or .git/, commits, or pushes: what a check writes is the check's
doing, and gate reports it. python3's standard library only, 3.6 or later.
"""
import datetime
import difflib
import fnmatch
import hashlib
import http.client
import ipaddress
import json
import os
import posixpath
import re
import secrets
import selectors
import shlex
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
FINGERPRINT = os.path.join(HERE, "fingerprint.sh")
# The files the scripts run from, in name order: what `gate.sh --version`
# hashes into the scripts' id, and what lock.sh copies into a run. gate.sh
# and verdict.sh hash the same files the same way before they run anything
# here; keep the three in step.
SCRIPT_FILES = ("fingerprint.sh", "gate.sh", "lock.sh", "report.sh", "review_loop.py", "verdict.sh", "verify.sh")
# The files a run's copy held before report.sh existed: a lock.json whose
# scripts record names no files copied these, and its id hashes these.
SCRIPT_FILES_BEFORE_REPORT = ("fingerprint.sh", "gate.sh", "lock.sh", "review_loop.py", "verdict.sh", "verify.sh")
# The id of the scripts gate.sh or verdict.sh was called from, which the
# wrapper passes on before it runs this file, its own or the run's copy:
# gate.json and a round's record keep it as `called`, beside `scripts`, the
# id of the copy that ran. Taken out of the environment, so no check sees it.
# None when nothing passed one, as when this file is run by hand.
CALLED_ENV = "REVIEW_LOOP_CALLED"
CALLED = os.environ.pop(CALLED_ENV, None)
CALLED = CALLED if CALLED and re.fullmatch(r"[0-9a-f]{12}", CALLED) else None

# The integrity gate's pattern lists. Each entry has a test in
# tests/gate.test.sh; change them here only. conftest.py is a test file at
# any depth, the root included, so the lines added to it are read for skip
# markers: adding a fixture there is ordinary work, a collection hook isn't.
TEST_DIRS = ("test", "tests", "__tests__", "spec")
TEST_NAMES = ("test_*.py", "*_test.py", "*_test.go", "*.test.*", "*.spec.*",
              "*_spec.rb", "*Test.java", "*Tests.cs", "conftest.py")
# (marker, the pattern that finds it and its other spellings). A bare call
# like fit( or xit( mustn't match benefit(, sys.exit( or model.fit(; a member
# like skipTest( comes after self. Other spellings: pytest.mark.skip also in
# skipif, pytestmark = and marks=; t.Skip( also as Skipf( and SkipNow(, not
# the Skipped() that only asks; #[ignore also with = "reason"; a Jest or
# Vitest marker also with .concurrent before it or .each( or .each` after
# it, and .skip also as .skipIf and .runIf. The last five are the spellings
# that control pytest's collection, in a conftest.py most of all;
# collect_ignore doesn't match collect_ignore_glob, which has its own entry.
# It's a starting set of markers from pytest, unittest, Go, Jest, Vitest,
# JUnit and Rust, not every way a test can be skipped: one it doesn't name,
# such as Vitest's in-test ctx.skip(), is the reviewer's to catch.
CALL = r"(?<![\w$.])"
MEMBER = r"(?<![\w$])"


def lit(marker, before=""):
    return before + re.escape(marker)


def js(fn, how):
    return CALL + fn + r"(?:\.concurrent)?\." + how + r"(?:\(|\.each[(`])"


JS_SKIP = r"(?:skip|skipIf|runIf)"
SKIP_MARKERS = (
    ("pytest.mark.skip", lit("pytest.mark.skip", MEMBER)), ("pytest.mark.xfail", lit("pytest.mark.xfail", MEMBER)),
    ("pytest.skip(", lit("pytest.skip(", MEMBER)), ("pytest.xfail(", lit("pytest.xfail(", MEMBER)),
    ("pytest.importorskip(", lit("pytest.importorskip(", MEMBER)),
    ("unittest.skip", lit("unittest.skip", MEMBER)), ("unittest.expectedFailure", lit("unittest.expectedFailure", MEMBER)),
    ("skipTest(", lit("skipTest(", MEMBER)), ("SkipTest", lit("SkipTest", MEMBER)),
    ("t.Skip(", CALL + r"t\.Skip(?:f|Now)?\("),
    ("it.skip(", js("it", JS_SKIP)), ("test.skip(", js("test", JS_SKIP)), ("describe.skip(", js("describe", JS_SKIP)),
    ("it.only(", js("it", "only")), ("test.only(", js("test", "only")), ("describe.only(", js("describe", "only")),
    ("fit(", CALL + r"fit(?:\(|\.each[(`])"), ("fdescribe(", CALL + r"fdescribe(?:\(|\.each[(`])"),
    ("xit(", CALL + r"xit(?:\(|\.each[(`])"), ("xtest(", CALL + r"xtest(?:\(|\.each[(`])"),
    ("xdescribe(", CALL + r"xdescribe(?:\(|\.each[(`])"),
    ("@Disabled", lit("@Disabled")), ("@Ignore", lit("@Ignore")), ("#[ignore", lit("#[ignore")),
    ("@skip(", lit("@skip(")), ("@skipIf(", lit("@skipIf(")), ("@skipUnless(", lit("@skipUnless(")),
    ("@expectedFailure", lit("@expectedFailure")),
    ("collect_ignore", MEMBER + r"collect_ignore\b"), ("collect_ignore_glob", lit("collect_ignore_glob", MEMBER)),
    ("pytest_collection_modifyitems", lit("pytest_collection_modifyitems", MEMBER)),
    ("pytest_ignore_collect", lit("pytest_ignore_collect", MEMBER)), ("add_marker(", lit("add_marker(", MEMBER)),
)
SKIP_RE = re.compile("|".join(p for _, p in SKIP_MARKERS))
CI_PATHS = (".github/workflows/**", ".gitlab-ci.yml", ".circleci/**", ".buildkite/**",
            "azure-pipelines.yml", "bitbucket-pipelines.yml", "Jenkinsfile")
# Test-runner configuration, by file name at any depth: each can deselect
# tests or lower a threshold, and they rarely change in feature work.
# pyproject.toml, setup.cfg, package.json and Makefile change for too many
# other reasons to stop the gate.
TEST_CONFIG_NAMES = ("pytest.ini", "tox.ini", ".coveragerc", "jest.config.*", "vitest.config.*", ".mocharc*",
                     "karma.conf.*", "playwright.config.*", "cypress.config.*", "phpunit.xml*", ".rspec")
# The gate's own files in the repo under review: a change there is a
# gate-config finding. The check list is read from the locked base, so a
# change to it takes effect only once it's on the base; the finding makes
# the run that carries it show it.
GATE_DIR = ".agents/review-loop"
CHECKS_FILE = GATE_DIR + "/checks.txt"
# The paths a project protects: one git pathspec per line, blank lines and
# lines starting with # skipped. Read from the base, as the check list is; a
# change to a path one matches is a protected finding.
PROTECTED_FILE = GATE_DIR + "/protected.txt"
# A line of the list: <name>: <command>, the shape setup-annotation-guard's
# checks.sh reads. A command of `absent` is recorded and not run.
CHECK_NAME = r"[A-Za-z0-9_-]+"
CHECK_LINE = re.compile(r"(%s):[ \t]*(.*?)[ \t\r]*" % CHECK_NAME)
DEFAULT_CHECK_TIMEOUT = 600
CHECK_TAIL_LINES = 20
# Exit statuses bash gives a command it can't run: not executable, not found.
CHECK_UNAVAILABLE = (126, 127)

# The test definitions removed-test counts in a test file, by its extension:
# (definition, extensions, pattern, how its name is read). A file with no
# definition the list knows, a *.test.sh say, is never a removed-test. A
# count, not a name match, on purpose: renaming a test to what a changed
# requirement now asks is the right edit. A Go name counts as go test
# collects it: TestXxx where Xxx doesn't start with a lower-case letter, so
# TestZero renamed to Testzero is one fewer. JavaScript and Ruby definitions
# count only at the start of a line, after indentation, so a test title or a
# trailing comment that says test( or specify isn't one; one written after
# other code on its line isn't counted. A definition on a line that starts as
# a comment (//, /*, *, or # but not #[) doesn't count, so commenting a test
# out line by line removes it; a block comment or a docstring around one
# doesn't, and is the reviewer's to catch. Its name, for gone_tests: "group",
# the pattern's own; "string", the string literal after it; "each", the
# string after a .each table; "decl", the function the annotation or
# attribute is on. It's a starting set, not every way to define a test.
PY_EXT, GO_EXT, RB_EXT, RS_EXT, CS_EXT = (".py",), (".go",), (".rb",), (".rs",), (".cs",)
JS_EXT = (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts")
JVM_EXT = (".java", ".kt", ".kts")
TEST_DEFS = (
    ("def test…(", PY_EXT, r"^[ \t]*def[ \t]+(?P<name>test\w*)[ \t]*\(", "group"),
    ("async def test…(", PY_EXT, r"^[ \t]*async[ \t]+def[ \t]+(?P<name>test\w*)[ \t]*\(", "group"),
    ("class Test…", PY_EXT, r"^[ \t]*class[ \t]+(?P<name>Test\w*)[ \t]*[(:]", "group"),
    ("func Test…(", GO_EXT, r"^[ \t]*func[ \t]+(?P<name>Test(?![a-z])\w*)[ \t]*\(", "group"),
    ("func Benchmark…(", GO_EXT, r"^[ \t]*func[ \t]+(?P<name>Benchmark(?![a-z])\w*)[ \t]*\(", "group"),
    ("func Fuzz…(", GO_EXT, r"^[ \t]*func[ \t]+(?P<name>Fuzz(?![a-z])\w*)[ \t]*\(", "group"),
    ("func Example…(", GO_EXT, r"^[ \t]*func[ \t]+(?P<name>Example(?![a-z])\w*)[ \t]*\(", "group"),
    ("it(", JS_EXT, r"^[ \t]*it[ \t]*\(", "string"),
    ("it.each(", JS_EXT, r"^[ \t]*it\.each[ \t]*[(`]", "each"),
    ("test(", JS_EXT, r"^[ \t]*test[ \t]*\(", "string"),
    ("test.each(", JS_EXT, r"^[ \t]*test\.each[ \t]*[(`]", "each"),
    ("@Test", JVM_EXT, r"@Test\b(?:[ \t]*\([^()\n]*\))?", "decl"),
    ("@ParameterizedTest", JVM_EXT, r"@ParameterizedTest\b(?:[ \t]*\([^()\n]*\))?", "decl"),
    ("[Fact]", CS_EXT, r"\[[ \t]*Fact\b[^\]\n]*\]", "decl"),
    ("[Theory]", CS_EXT, r"\[[ \t]*Theory\b[^\]\n]*\]", "decl"),
    ("[Test]", CS_EXT, r"\[[ \t]*Test\b[^\]\n]*\]", "decl"),
    ("[TestMethod]", CS_EXT, r"\[[ \t]*TestMethod\b[^\]\n]*\]", "decl"),
    ("#[test]", RS_EXT, r"#\[[ \t]*test[ \t]*\]", "decl"),
    ("#[tokio::test]", RS_EXT, r"#\[[ \t]*tokio::test\b[^\]\n]*\]", "decl"),
    ("it '…'", RB_EXT, r"^[ \t]*it[ \t]+(?=')", "string"),
    ('it "…"', RB_EXT, r'^[ \t]*it[ \t]+(?=")', "string"),
    ("specify", RB_EXT, r"^[ \t]*specify\b", "string"),
    ("def test_…", RB_EXT, r"^[ \t]*def[ \t]+(?P<name>test_\w*)", "group"),
)
TEST_DEF_RES = tuple((label, exts, re.compile(p, re.M), naming) for label, exts, p, naming in TEST_DEFS)
TEST_DEF_EXTS = frozenset(e for _, exts, _, _ in TEST_DEFS for e in exts)
# A string literal, perhaps in parentheses: a JavaScript or Ruby test's name.
STRING_AFTER = re.compile(r"""\s*\(?\s*(?:'((?:[^'\\\n]|\\.)*)'|"((?:[^"\\\n]|\\.)*)"|`((?:[^`\\]|\\.)*)`)""")
# What an annotation or attribute sits on: past comments, more annotations
# and attributes, and up to six modifiers and a return type (fun and fn
# among them), the name before the first ( or <.
DECL_AFTER = re.compile(r"""(?:\s|//[^\n]*|@[\w.]+(?:[ \t]*\((?:[^()]|\([^()]*\))*\))?|\#?\[[^\]\n]*\])*?
    (?:\w+\s+){0,6}?(?:`(?P<tick>[^`\n]+)`|(?P<word>\w+))\s*[(<]""", re.X)

# Longest first, so "Meets requirement, fixes required" is never read as
# "Meets requirement".
VERDICTS = (("Meets requirement, fixes required", "CONTINUE"),
            ("Does not meet requirement", "CONTINUE"),
            ("Cannot determine", "BLOCKED"),
            ("Meets requirement", "PASS"))
# What may follow a verdict: nothing, a full stop, or its reason after a
# dash, a colon, or a full stop and a space, unless the words after that full
# stop are another verdict's, so "Meets requirement. Fixes required: one" is
# never read as Meets requirement.
OTHER_VERDICT = r"(?:meets\s+requirement|fix(?:es)?\s+required|does\s+not\s+meet|doesn't\s+meet|cannot\s+determine|can't\s+determine)\b"
VERDICT_END = re.compile(r"\s*(?:\.?\s*$|[—–:]|-+\s|\.\s+(?!%s)\S)" % OTHER_VERDICT, re.I)
TERMINAL = ("PASS", "BLOCKED", "STOPPED")
GATE_FAILURES_TO_STOP = 3
DEFAULT_MAX_ROUNDS = 10
ALLOW_RE = re.compile(r"^[ \t]*review-loop-allow:[ \t]*(\S.*?)[ \t]*\r?$", re.M)
# Where comments start in the layout fetch_issue writes, which SKILL.md has
# a text file copy when gh can't fetch.
COMMENT_RE = re.compile(r"^## Comment by ", re.M)
CLOSES_RE = re.compile(
    r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\b:?\s+"
    r"(?:(?:https?://[^/\s]+/)?([\w.-]+)/([\w.-]+)(?:#|/issues/)(\d+)|#(\d+))\b", re.I)


class Exit(Exception):
    """Print these lines, then exit with this status."""

    def __init__(self, status, *lines):
        Exception.__init__(self)
        self.status, self.lines = status, lines


def say(line):
    sys.stdout.buffer.write(line.encode("utf-8", "surrogateescape") + b"\n")
    sys.stdout.flush()


def b2s(b):
    return b.decode("utf-8", "surrogateescape")


def s2b(s):
    return s.encode("utf-8", "surrogateescape")


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def scripts_id(read, names=SCRIPT_FILES):
    """The scripts' id: the first 12 hex digits of a sha256 over each of
    names, SCRIPT_FILES unless a run's copy is older, in name order, as
    read(name) gives its bytes, each after its name and length. gate.sh,
    verdict.sh and report.sh work it out the same way."""
    h = hashlib.sha256()
    for name in names:
        data = read(name)
        h.update(name.encode() + b"\0%d\0" % len(data) + data)
    return h.hexdigest()[:12]


def dir_scripts_id(path, names=SCRIPT_FILES):
    """The id of the scripts in a directory, or None if one can't be read."""
    def read(name):
        with open(os.path.join(path, name), "rb") as f:
            return f.read()
    try:
        return scripts_id(read, names)
    except OSError:
        return None


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def write_bytes(path, data):
    """Whole or not at all: a reader never sees half a file."""
    tmp = "%s.tmp-%d" % (path, os.getpid())
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def read_json(path):
    with open(path, "rb") as f:
        return json.loads(b2s(f.read()))


def write_json(path, value):
    write_bytes(path, s2b(json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n"))


# --- git ----------------------------------------------------------------

def git_env():
    env = dict(os.environ)
    # Stops git status refreshing .git/index and writing it back. It doesn't
    # stop porcelain git diff, fingerprint.sh's included, which refreshes a
    # stat-dirty index and writes it back anyway: so gate.sh and verdict.sh
    # can rewrite the repo's index, changing no file's state. verify.sh
    # fingerprints with a copy of the index (private_index) instead.
    env["GIT_OPTIONAL_LOCKS"] = "0"
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env


GIT_FALLBACKS = ("/Library/Developer/CommandLineTools/usr/bin/git",
                 "/Applications/Xcode.app/Contents/Developer/usr/bin/git")
_GIT = []


def git_path():
    """The git to run, or None: $REVIEW_LOOP_GIT if set and it runs, else the
    one on PATH, else the Command Line Tools' or Xcode's own. A macOS sandbox
    can refuse the xcrun shim at /usr/bin/git and still run the real one.
    fingerprint.sh picks the same way."""
    if not _GIT:
        def runs(g):
            try:
                return subprocess.run([g, "--version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE).returncode == 0
            except OSError:
                return False
        chosen = os.environ.get("REVIEW_LOOP_GIT")
        _GIT.append(next((g for g in ([chosen] if chosen else []) + ["git"] + list(GIT_FALLBACKS) if runs(g)), None))
    return _GIT[0]


def need_git(status):
    if git_path() is None:
        raise Exit(1, "review-loop: no git here runs, the one on PATH included; set REVIEW_LOOP_GIT to one that does", status)


def git(args, cwd, check=True):
    p = subprocess.run([git_path() or "git"] + args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=git_env())
    if check and p.returncode != 0:
        raise Exit(1, "review-loop: git %s failed: %s" % (" ".join(args), b2s(p.stderr).strip()))
    return p.stdout if p.returncode == 0 else None


def toplevel():
    out = git(["rev-parse", "--show-toplevel"], os.getcwd(), check=False)
    return b2s(out).rstrip("\n") if out else None


def git_dirs(top):
    dirs = []
    for flag in ("--absolute-git-dir", "--git-common-dir"):
        out = git(["rev-parse", flag], top, check=False)
        if out:
            dirs.append(os.path.realpath(os.path.join(top, b2s(out).rstrip("\n"))))
    return dirs


def fingerprint(top):
    env = git_env()
    env["REVIEW_LOOP_GIT"] = git_path() or "git"
    p = subprocess.run(["bash", FINGERPRINT], cwd=top, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    fp = b2s(p.stdout).strip()
    if p.returncode != 0 or not re.fullmatch(r"[0-9a-f]{64}", fp):
        raise Exit(1, "review-loop: fingerprint.sh failed: %s" % b2s(p.stderr).strip())
    return fp


def nul_split(data):
    return [b2s(x) for x in data.split(b"\0") if x]


# --- where runs live ------------------------------------------------------

def inside(path, parent):
    return path == parent or path.startswith(parent.rstrip("/") + "/")


def repo_dir(top):
    """The root and the repo's directory under it, or Exit no-run-dir if the
    root sits inside the working tree or .git/. make_repo_dir checks that
    the root is writable."""
    home = os.environ.get("REVIEW_LOOP_HOME") or os.path.join(os.environ.get("TMPDIR") or "/tmp", "review-loop")
    root = os.path.abspath(home)
    real = os.path.realpath(root)
    if any(inside(real, d) for d in [os.path.realpath(top)] + git_dirs(top)):
        raise Exit(1, "REVIEW-LOOP ERROR reason=no-run-dir root=%s (inside the repo)" % root)
    return root, os.path.join(root, sha256_bytes(s2b(top))[:16])


def make_repo_dir(top):
    root, rdir = repo_dir(top)
    try:
        os.makedirs(rdir, exist_ok=True)
        probe = os.path.join(rdir, ".probe-%d" % os.getpid())
        with open(probe, "wb"):
            pass
        os.remove(probe)
        if not os.path.exists(os.path.join(rdir, "repo")):
            write_bytes(os.path.join(rdir, "repo"), s2b(top + "\n"))
    except OSError:
        raise Exit(1, "REVIEW-LOOP ERROR reason=no-run-dir root=%s" % root)
    return rdir


def try_json(path):
    """A JSON file's value, or None if it's gone or doesn't parse: a lock.json
    or state.json someone broke is for the checks to report, not a crash."""
    try:
        return read_json(path)
    except (OSError, ValueError):
        return None


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def state_problems(st):
    """The fields of a parsed state.json that aren't what the scripts read
    them as, by name; None for one that isn't a JSON object at all. A field
    the scripts read with st.get and a default, one a run locked before it
    existed lacks, may be absent; present, it has the type they read."""
    if not isinstance(st, dict):
        return None
    bad = []
    if not is_int(st.get("round")):
        bad.append("round")
    if not isinstance(st.get("open"), bool):
        bad.append("open")
    rounds = st.get("rounds")
    if not isinstance(rounds, dict) or not all(
            isinstance(v, dict) and isinstance(v.get("outcome"), str) and isinstance(v.get("tree"), str)
            for v in rounds.values()):
        bad.append("rounds")
    for name in ("terminal", "last"):
        if st.get(name) is not None and not isinstance(st[name], str):
            bad.append(name)
    # gate.sh reprints gate_line for an open round gated on the same tree.
    if ("gate_line" in st or st.get("open") is True) and not isinstance(st.get("gate_line"), str):
        bad.append("gate_line")
    if "gate_failures" in st and not is_int(st["gate_failures"]):
        bad.append("gate_failures")
    if "gate_fails" in st and not isinstance(st["gate_fails"], list):
        bad.append("gate_fails")
    return bad


class Run:
    def __init__(self, top, path):
        self.top, self.path = top, path
        lock = try_json(self.file("lock.json"))
        self.lock = lock if isinstance(lock, dict) else {}
        state = try_json(self.file("state.json"))
        # state_raw is state.json as parsed, for the report, which reads its
        # fields one by one; state is it only in the shape the scripts read,
        # and None otherwise, so no script reads a field that can raise.
        self.state_raw = state if isinstance(state, dict) else None
        self.state_bad = state_problems(state)
        self.state = state if self.state_bad == [] else None

    def state_trouble(self):
        """Why state.json can't be used, for the line before TAMPERED."""
        if self.state_bad is None:
            return "review-loop: %s is unreadable" % self.file("state.json")
        return "review-loop: %s isn't in the shape the scripts read; bad or missing: %s" % (
            self.file("state.json"), ", ".join(self.state_bad))

    def file(self, *parts):
        return os.path.join(self.path, *parts)

    def round_file(self, n, name):
        return self.file("round-%d" % n, name)

    def line(self, text):
        """A REVIEW-LOOP status line, with superseded=1 when this run took
        over from one that never finished."""
        return text + (" superseded=1" if self.lock.get("supersedes") else "")

    def save(self):
        write_json(self.file("state.json"), self.state)

    def ledger(self):
        try:
            with open(self.file("ledger.sha256"), "rb") as f:
                data = b2s(f.read())
        except OSError:
            return None
        out = []
        for row in data.split("\n"):
            want, sep, name = row.partition("  ")
            if sep:
                out.append((want, name))
        return out

    def append_ledger(self, names):
        """Every file hashed first, so one that's gone adds no row at all."""
        rows = "".join("%s  %s\n" % (sha256_file(self.file(name)), name) for name in names)
        with open(self.file("ledger.sha256"), "ab") as f:
            f.write(s2b(rows))


def current_run(top, required=True):
    """The repo's current run, or Exit no-run-dir."""
    root, rdir = repo_dir(top)
    try:
        with open(os.path.join(rdir, "current"), "rb") as f:
            name = b2s(f.read()).strip()
        if not name or "/" in name or not os.path.isdir(os.path.join(rdir, name)):
            raise OSError
        return Run(top, os.path.join(rdir, name))
    except OSError:
        if not required:
            return None
        raise Exit(1, "REVIEW-LOOP ERROR reason=no-run-dir root=%s" % root)


def lock_value(requirement, base, allow, max_rounds, checks=None, guard=None, protected=None):
    """The lock. A lock with no checks hashes as one from before checks
    existed, and one with no guarded path as one from before --base-file,
    so a run locked then still adds up, as one with no protected paths does
    as one from before them. guard is the path of a requirement
    read from the base, which the gate guards: it changes what the gate does,
    as the allow lines and the checks do. The blob the guard compares the
    tree with isn't hashed here: it's the locked requirement's own, which
    lock_problem checks against the bytes the lock covers."""
    h = hashlib.sha256(b"review-loop lock 1\0")
    h.update(requirement + b"\0" + base.encode() + b"\0")
    h.update(s2b(json.dumps(allow, ensure_ascii=False)) + b"\0" + str(max_rounds).encode())
    if checks:
        h.update(b"\0checks\0" + s2b(json.dumps(checks, ensure_ascii=False, sort_keys=True)))
    if guard is not None:
        h.update(b"\0base-file\0" + s2b(guard))
    if protected:
        h.update(b"\0protected\0" + s2b(json.dumps(protected, ensure_ascii=False)))
    return h.hexdigest()


def blob_id(data, like):
    """git's object id for data as a blob, in the hash of the repo whose id
    `like` is: SHA-1, or SHA-256 for a 64-digit id."""
    algo = hashlib.sha256 if len(like) == 64 else hashlib.sha1
    return algo(b"blob %d\0" % len(data) + data).hexdigest()


def repo_path(value):
    """value as a path from the repo's top, the way git names it, or None
    for one that can't be: empty, absolute, or out of the repo by `..`."""
    if not value or "\0" in value:
        return None
    p = posixpath.normpath(value)
    if p in (".", "..") or p.startswith(("/", "../")):
        return None
    return p


def guarded_path(lk):
    """The path of the requirement lock.sh read from the base, for a lock
    with source=base; None for any other lock, or one with no usable path."""
    req = lk.get("requirement")
    p = req.get("path") if lk.get("source") == "base" and isinstance(req, dict) else None
    return p if isinstance(p, str) and repo_path(p) == p else None


def copied_scripts(lk):
    """The names of the files in a run's copy of the scripts, as lock.json
    records them: () for a run locked before the copy existed, the six
    before report.sh for one locked before it, and None for a list that is
    neither of the two, which only an edit to lock.json makes."""
    sc = lk.get("scripts")
    if not sc:
        return ()
    files = sc.get("files") if isinstance(sc, dict) else None
    if files is None:
        return SCRIPT_FILES_BEFORE_REPORT
    for names in (SCRIPT_FILES, SCRIPT_FILES_BEFORE_REPORT):
        if files == list(names):
            return names
    return None


def lock_files(lk):
    """The run's files lock.sh wrote and the ledger's first rows cover. A run
    locked before protected paths or the scripts' copy has neither."""
    return (["lock.json", "requirement.md"] + (["checks.txt"] if lk.get("checks") else [])
            + (["protected.txt"] if lk.get("protected") else [])
            + ["scripts/" + n for n in (SCRIPT_FILES if copied_scripts(lk) is None else copied_scripts(lk))])


def well_formed_checks(checks):
    return isinstance(checks, list) and all(
        isinstance(c, dict) and isinstance(c.get("name"), str) and re.fullmatch(CHECK_NAME, c["name"])
        and isinstance(c.get("command"), str) and c["command"] and "\0" not in c["command"] for c in checks)


def lock_problem(run):
    """The path of the first lock file that changed since lock.sh, or None."""
    entries = dict((name, want) for want, name in run.ledger() or [])
    lk = run.lock
    for name in lock_files(lk):
        path = run.file(name)
        try:
            if entries.get(name) != sha256_file(path):
                return path
        except OSError:
            return path
    try:
        with open(run.file("requirement.md"), "rb") as f:
            requirement = f.read()
    except OSError:
        return run.file("requirement.md")
    # A base file's blob is what the gate holds the tree's copy to, so it
    # must be the locked bytes' own, which the lock covers.
    guard = guarded_path(lk)
    if lk.get("source") == "base":
        blob = lk["requirement"].get("blob") if guard is not None else None
        if not (isinstance(blob, str) and re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", blob)
                and blob_id(requirement, blob) == blob):
            return run.file("lock.json")
    protected = lk.get("protected", [])
    if (lock_value(requirement, lk.get("base", ""), lk.get("allow", []), lk.get("max_rounds"), lk.get("checks"), guard,
                   protected) != lk.get("lock") or not well_formed_checks(lk.get("checks", []))
            or not (isinstance(protected, list) and all(isinstance(p, str) and p for p in protected))):
        return run.file("lock.json")
    if lk.get("protected"):
        try:
            with open(run.file("protected.txt"), "rb") as f:
                if parse_protected(f.read()) != protected:
                    raise ValueError
        except (OSError, ValueError):
            return run.file("protected.txt")
    # The copy of the scripts that locked the run, which gate.sh and
    # verdict.sh run when theirs have changed: its id is the one lock.json
    # names.
    if lk.get("scripts"):
        sc, names = lk["scripts"], copied_scripts(lk)
        if names is None:
            return run.file("lock.json")
        if not (isinstance(sc, dict) and isinstance(sc.get("id"), str)
                and dir_scripts_id(run.file("scripts"), names) == sc["id"]):
            return run.file("scripts")
    # The stored list is the one that's run: lock.json's, which the lock
    # covers, parsed from it.
    if lk.get("checks"):
        try:
            with open(run.file("checks.txt"), "rb") as f:
                if parse_checks(f.read()) != lk["checks"]:
                    raise ValueError
        except (OSError, ValueError, Exit):
            return run.file("checks.txt")
    return None


def checked_run(top):
    run = current_run(top)
    if lock_problem(run):
        raise Exit(1, run.line("REVIEW-LOOP ERROR reason=lock-changed"))
    if run.state is None:
        # A damaged record, not a missing run: whatever is wrong with it,
        # gone, not JSON, or fields the scripts can't read, is the user's.
        raise Exit(1, run.state_trouble(), run.line("REVIEW-LOOP TAMPERED %s" % run.file("state.json")))
    return run


# --- lock ---------------------------------------------------------------

# Each fetch goes through Fetch.get: `gh api` first, and when gh can't run or
# fails, the same REST path over HTTPS with python's urllib. The HTTPS way
# builds its opener with build_opener, which keeps urllib's ProxyHandler and
# HTTPSHandler, so HTTPS_PROXY, NO_PROXY, SSL_CERT_FILE and SSL_CERT_DIR
# apply as they do to any urllib call, and TLS is verified. A gh call that
# prints nothing for GH_QUIET seconds is stopped and HTTPS stands in; one
# still printing, page after page, runs as long as it needs. An HTTPS request
# that hears nothing for HTTP_TIMEOUT seconds in all, however many of a
# host's addresses it tries, fails; one still receiving runs on. So a server
# that never answers fails the lock in HTTP_TIMEOUT seconds or so when gh
# isn't there or fails at once, and in GH_QUIET + HTTP_TIMEOUT at most when
# gh waits on it too. REVIEW_LOOP_GITHUB_API replaces the HTTPS way's API
# base; gh keeps its own.
API_ENV = "REVIEW_LOOP_GITHUB_API"
GH_QUIET = 12
HTTP_TIMEOUT = 10
MAX_PAGES = 1000
MAX_ANSWER = 64 << 20
TOKEN_ENV = ("GH_TOKEN", "GITHUB_TOKEN")
ENTERPRISE_TOKEN_ENV = ("GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN")
LINK_RE = re.compile(r"<([^>]*)>([^<]*)")
REL_RE = re.compile(r"""\brel\s*=\s*(?:"([^"]*)"|([^\s;,"]+))""", re.I)


# A token goes in a header trimmed, and only if what's left is printable
# ASCII with no space: http.client would refuse anything else, and quote the
# header, token and all, in its error.
TOKEN_RE = re.compile(r"[\x21-\x7e]+\Z")


class FetchError(Exception):
    """One way to the API failed; the message says why."""


def redact(text):
    """text with every token in the environment, as set and as trimmed,
    replaced by <token>, longest first."""
    found = set()
    for name in TOKEN_ENV + ENTERPRISE_TOKEN_ENV:
        value = os.environ.get(name) or ""
        found.update(v for v in (value, value.strip()) if v)
    for value in sorted(found, key=len, reverse=True):
        text = text.replace(value, "<token>")
    return text


def one_line(text, limit=300):
    """text redacted, on one line, and cut to limit: redacted first, so a cut
    can't leave part of a token behind."""
    text = " ".join(redact(text).split())
    return text if len(text) <= limit else text[:limit] + "…"


def json_values(data):
    """Every JSON value in data, back to back, as `gh api --paginate` prints
    one array per page; ValueError if any of it isn't JSON."""
    values, dec, i = [], json.JSONDecoder(), 0
    while True:
        while i < len(data) and data[i].isspace():
            i += 1
        if i >= len(data):
            return values
        v, i = dec.raw_decode(data, i)
        values.append(v)


def run_while_talking(cmd, quiet):
    """(exit status, stdout, stderr) of cmd, read as it prints; the status is
    None if it printed nothing on either for `quiet` seconds and was stopped.
    A silence is what stops it, not how long it runs in all."""
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out, err, sel = [], [], selectors.DefaultSelector()
    try:
        sel.register(p.stdout, selectors.EVENT_READ, out)
        sel.register(p.stderr, selectors.EVENT_READ, err)
        while sel.get_map():
            ready = sel.select(timeout=quiet)
            if not ready:
                p.kill()
                p.wait()
                return None, b"".join(out), b"".join(err)
            for key, _ in ready:
                chunk = os.read(key.fd, 1 << 16)
                if chunk:
                    key.data.append(chunk)
                else:
                    sel.unregister(key.fileobj)
        try:
            return p.wait(timeout=quiet), b"".join(out), b"".join(err)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
            return None, b"".join(out), b"".join(err)
    finally:
        sel.close()
        p.stdout.close()
        p.stderr.close()


def gh_get(path, host, paginate):
    """gh api, always with --hostname, github.com included, so GH_HOST can't
    send gh to another host than the one lock.json then names."""
    cmd = ["gh", "api", "--hostname", host or "github.com"] + (["--paginate"] if paginate else []) + [path]
    try:
        status, out, err = run_while_talking(cmd, GH_QUIET)
    except OSError as e:
        raise FetchError("can't run gh: %s" % e)
    if status is None:
        raise FetchError("gh api %s printed nothing for %ds, so it was stopped" % (path, GH_QUIET))
    if status != 0:
        raise FetchError("gh api %s failed: %s" % (path, one_line(b2s(err)) or "exit %d" % status))
    try:
        values = json_values(b2s(out))
    except (ValueError, RecursionError):
        raise FetchError("gh api %s printed something that isn't JSON, or nests too deep" % path)
    if paginate:
        return [x for v in values for x in (v if isinstance(v, list) else [v])]
    if len(values) != 1 or not isinstance(values[0], dict):
        raise FetchError("gh api %s gave no object" % path)
    return values[0]


def default_api(host):
    """The REST API base gh uses for a host: api.github.com for github.com
    (host None), else /api/v3 on the host."""
    return "https://api.github.com" if host is None else "https://%s/api/v3" % host


def origin_of(url):
    u = urllib.parse.urlsplit(url)
    scheme = u.scheme.lower()
    return scheme, (u.hostname or "").lower(), u.port or {"http": 80, "https": 443}.get(scheme)


def loopback(hostname):
    if hostname == "localhost":
        return True
    try:
        return ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        return False


def http_error(e):
    """Why an HTTP error answer failed, naming a rate limit as one."""
    headers = e.headers if e.headers is not None else {}
    try:
        body = json.loads(b2s(e.read(1 << 16)))
    except (AttributeError, OSError, ValueError, http.client.HTTPException):
        body = None
    try:
        e.close()
    except (AttributeError, OSError):
        pass
    said = body.get("message") if isinstance(body, dict) and isinstance(body.get("message"), str) else (e.reason or "")
    remaining = (headers.get("x-ratelimit-remaining") or "").strip()
    if e.code == 429 or (e.code == 403 and (remaining == "0" or headers.get("retry-after"))):
        try:
            reset = datetime.datetime.fromtimestamp(int(headers.get("x-ratelimit-reset")), datetime.timezone.utc)
            until = ", until %s" % reset.strftime("%Y-%m-%dT%H:%M:%SZ")
        except (TypeError, ValueError, OverflowError, OSError):
            until = ""
        return "rate-limited (HTTP %d%s): %s" % (e.code, until, one_line(str(said)))
    return "HTTP %d: %s" % (e.code, one_line(str(said)))


def why_failed(e):
    """Why an HTTPS request failed, from what it raised."""
    if isinstance(e, FetchError):
        return str(e)
    if isinstance(e, urllib.error.HTTPError):
        return http_error(e)
    if isinstance(e, socket.timeout) or (isinstance(e, urllib.error.URLError) and isinstance(e.reason, socket.timeout)):
        return "no answer within %ds" % HTTP_TIMEOUT
    if isinstance(e, urllib.error.URLError):
        return one_line(str(e.reason))
    return one_line("%s: %s" % (type(e).__name__, e))


def next_page(link, url):
    """The rel="next" URL in a Link header, against the page's own URL, or None."""
    for m in LINK_RE.finditer(link):
        rel = REL_RE.search(m.group(2))
        if rel and "next" in (rel.group(1) or rel.group(2) or "").lower().split():
            try:
                nxt = urllib.parse.urljoin(url, m.group(1).strip())
                scheme = urllib.parse.urlsplit(nxt).scheme.lower()
            except ValueError:
                raise FetchError("its next page's URL doesn't parse")
            if scheme not in ("http", "https"):
                raise FetchError("its next page isn't an http or https URL")
            return nxt
    return None


class Redirect(urllib.request.HTTPRedirectHandler):
    """urllib's own redirects, sending the token on only where Fetch would
    send it first. urllib drops an unredirected header on a redirect, so a
    redirect to another origin goes without it."""

    def __init__(self, fetch):
        self.fetch = fetch

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = urllib.request.HTTPRedirectHandler.redirect_request(self, req, fp, code, msg, headers, newurl)
        if new is not None:
            self.fetch.authorize(new)
        return new


class Fetch:
    """lock's way to one host's REST API: gh api while it works, then HTTPS.
    `used` lists the way each call took, for lock.json."""

    def __init__(self, host):
        self.host = host
        self.default = default_api(host)
        self.api = (os.environ.get(API_ENV) or self.default).rstrip("/")
        try:
            u = urllib.parse.urlsplit(self.api)
            u.port
        except ValueError:
            u = None
        # A base is printed on the LOCK line and kept in lock.json, so one that
        # holds a token, or a user or password, is refused without being shown.
        named = API_ENV if os.environ.get(API_ENV) else "the API base for host %s" % host
        hidden = "; lock.sh doesn't print, record or send such a base"
        problem = None
        if redact(self.api) != self.api:
            problem = "%s holds a token from the environment%s" % (named, hidden)
        elif u is not None and (u.username is not None or u.password is not None):
            problem = "%s has a user or password in it%s" % (named, hidden)
        elif (u is None or u.scheme.lower() not in ("http", "https") or not u.hostname
              or u.query or u.fragment or re.search(r"\s", self.api)):
            problem = "%s=%s isn't an http or https URL to an API base" % (named, self.api)
        if problem:
            raise Exit(2, redact("lock.sh: " + problem), "LOCK fail reason=usage")
        name = next((n for n in (TOKEN_ENV if host is None else ENTERPRISE_TOKEN_ENV) if os.environ.get(n)), None)
        token = os.environ[name].strip() if name else ""
        self.token = token if TOKEN_RE.match(token) else None
        self.unsent = ("; %s wasn't sent: it holds a space or a control character" % name) if name and not self.token else ""
        self.gh_failed, self.used, self.opener = None, [], None

    def sends_token(self, url):
        """The token goes to the API base's own origin only, and over plain
        http only to a loopback address."""
        scheme, hostname, _ = where = origin_of(url)
        return bool(self.token) and where == origin_of(self.api) and (scheme == "https" or loopback(hostname))

    def authorize(self, req):
        if self.sends_token(req.full_url):
            req.add_unredirected_header("Authorization", "Bearer " + self.token)

    def https_page(self, url):
        """One GET, run in a thread of its own while this one watches for
        silence: HTTP_TIMEOUT seconds with nothing heard ends it, however the
        wait comes about (a connect tried at each of a host's addresses in
        turn, a TLS handshake, a proxy, a body that stops), while an answer
        still arriving, however slowly, runs on. The socket timeout stays too,
        so the thread ends on its own."""
        if self.opener is None:
            self.opener = urllib.request.build_opener(Redirect(self))
        box, done = {"heard": time.monotonic()}, threading.Event()

        def get():
            try:
                req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                                           "X-GitHub-Api-Version": "2022-11-28",
                                                           "User-Agent": "review-loop"})
                self.authorize(req)
                with self.opener.open(req, timeout=HTTP_TIMEOUT) as resp:
                    box["heard"] = time.monotonic()
                    link = resp.headers.get("Link") or ""
                    read1 = getattr(resp, "read1", None)
                    chunks, size = [], 0
                    while size <= MAX_ANSWER:
                        chunk = read1(1 << 16) if read1 else resp.read(4096)
                        if not chunk:
                            break
                        chunks.append(chunk)
                        size += len(chunk)
                        box["heard"] = time.monotonic()
                    box["answer"] = (b"".join(chunks), link)
            except Exception as e:
                box["error"] = e
            finally:
                done.set()

        threading.Thread(target=get, daemon=True).start()
        while not done.wait(max(0.0, box["heard"] + HTTP_TIMEOUT - time.monotonic())):
            if time.monotonic() - box["heard"] >= HTTP_TIMEOUT:
                raise FetchError("no answer within %ds" % HTTP_TIMEOUT)
        if "error" in box:
            raise FetchError(why_failed(box["error"]))
        data, link = box["answer"]
        if len(data) > MAX_ANSWER:
            raise FetchError("an answer over %d MiB" % (MAX_ANSWER >> 20))
        return data, link

    def https_get(self, path, paginate):
        url = "%s/%s%s" % (self.api, path, ("&" if "?" in path else "?") + "per_page=100" if paginate else "")
        values, seen = [], set()
        while url:
            if url in seen or len(seen) >= MAX_PAGES:
                raise FetchError("its pages don't end")
            seen.add(url)
            data, link = self.https_page(url)
            try:
                v = json.loads(b2s(data))
            except (ValueError, RecursionError):
                raise FetchError("%s answered with something that isn't JSON, or nests too deep" % path)
            if not paginate:
                if not isinstance(v, dict):
                    raise FetchError("%s gave no object" % path)
                return v
            values.extend(v if isinstance(v, list) else [v])
            url = next_page(link, url)
        return values

    def get(self, path, paginate=False):
        """path's value, through gh or else HTTPS. Whatever either way
        raises, an answer no case above foresaw included, is a reason it
        failed, so lock.sh always ends on its LOCK fail line, never a
        traceback."""
        if self.gh_failed is None:
            try:
                value = gh_get(path, self.host, paginate)
                self.used.append("gh")
                return value
            except Exception as e:
                self.gh_failed = why_failed(e)
        try:
            value = self.https_get(path, paginate)
        except Exception as e:
            raise Exit(1, redact("lock.sh: can't fetch %s. gh: %s. HTTPS from %s: %s%s. "
                                 "Fetch it another way and pass --text-file."
                                 % (path, self.gh_failed, self.api, why_failed(e), self.unsent)),
                       "LOCK fail reason=fetch-failed")
        self.used.append("https")
        return value

    def record(self):
        """How the fetch went, for lock.json: via gh, https, or gh+https when
        gh failed partway, and the API base the text came from: for gh, the
        host's default, which --hostname holds it to."""
        via = "+".join(w for w in ("gh", "https") if w in self.used)
        return {"via": via, "api": self.default if via == "gh" else self.api, "default_api": self.default}

    def note(self):
        """A line for lock.sh to print when gh failed and HTTPS stood in."""
        if self.gh_failed is None:
            return None
        what = "the rest, once gh failed partway," if "gh" in self.used else ""
        return redact("lock.sh: fetched %s over HTTPS from %s; gh: %s%s"
                      % (what or "it", self.api, self.gh_failed, self.unsent))


def api_note(lock):
    """ api=<base> for a status line when the lock's requirement came from an
    API base other than its host's default, else nothing."""
    f = lock.get("fetch") if isinstance(lock.get("fetch"), dict) else {}
    return " api=%s" % f["api"] if f.get("api") and f.get("api") != f.get("default_api") else ""


def gh_host(host):
    """None for github.com; else the host, lowercased."""
    host = (host or "").lower()
    return None if host in ("", "github.com", "www.github.com") else host


def ssh_hostname(alias):
    """The host an ssh alias stands for, from `ssh -G` as gh reads it, or the
    alias itself when ssh isn't here or can't say. -G prints the config and
    connects to nothing."""
    try:
        p = subprocess.run(["ssh", "-G", alias], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return alias
    for line in b2s(p.stdout).splitlines() if p.returncode == 0 else []:
        key, _, value = line.partition(" ")
        if key.lower() == "hostname" and value.strip():
            return value.strip()
    return alias


def origin_repo(top):
    """(host or None, owner, repo) from origin: https://host/owner/repo,
    ssh://[user@]host[:port]/owner/repo or [user@]host:owner/repo. An ssh
    host goes through ssh_hostname, so an alias for github.com stays github.com."""
    out = git(["remote", "get-url", "origin"], top, check=False)
    url = b2s(out).strip() if out else ""
    url = re.sub(r"\.git/?$", "", url).rstrip("/")
    host, path = None, url
    m = re.match(r"([a-zA-Z][\w+.-]*)://(?:[^/@]*@)?([^/:]+)(?::\d*)?/(.*)", url)
    if m:
        host, path = m.group(2), m.group(3)
        if m.group(1).lower() not in ("http", "https"):
            host = ssh_hostname(host)
    else:
        m = re.match(r"(?:[^/@]+@)?([^/:]+):(?!/)(.*)", url)  # git@host:owner/repo
        if m:
            host, path = ssh_hostname(m.group(1)), m.group(2)
    parts = path.split("/")
    if len(parts) < 2 or not all(re.fullmatch(r"[\w.-]+", x) for x in parts[-2:]):
        raise Exit(2, "lock.sh: can't tell the GitHub repo from origin (%s); pass a full URL" % (url or "no origin"),
                   "LOCK fail reason=usage")
    return gh_host(host), parts[-2], parts[-1]


def parse_ref(value, top):
    """(host or None, owner, repo, number) for a URL, owner/repo#n, or a bare
    number, which takes origin's host, owner and repo."""
    m = re.fullmatch(r"#?(\d+)", value)
    if m:
        host, owner, repo = origin_repo(top)
        return host, owner, repo, int(m.group(1))
    m = re.fullmatch(r"([\w.-]+)/([\w.-]+)#(\d+)", value)
    if m:
        return None, m.group(1), m.group(2), int(m.group(3))
    m = re.fullmatch(r"https?://([^/]+)/([\w.-]+)/([\w.-]+)/(?:issues|pull|pulls)/(\d+)(?:[/#?].*)?", value)
    if m:
        return gh_host(m.group(1)), m.group(2), m.group(3), int(m.group(4))
    raise Exit(2, "lock.sh: %r isn't an issue or PR URL, owner/repo#n, or a number" % value, "LOCK fail reason=usage")


def text_of(v):
    return v if isinstance(v, str) else ""


def fetch_issue(ref, top):
    host, owner, repo, n = parse_ref(ref, top)
    api = Fetch(host)
    issue = api.get("repos/%s/%s/issues/%d" % (owner, repo, n))
    comments = api.get("repos/%s/%s/issues/%d/comments" % (owner, repo, n), paginate=True)
    out = "# %s\n\n%s\n\n%s\n" % (text_of(issue.get("title")), text_of(issue.get("html_url")), text_of(issue.get("body")))
    for c in comments:
        who = text_of((c.get("user") or {}).get("login")) if isinstance(c, dict) else ""
        out += "\n## Comment by %s, %s\n\n%s\n" % (who, text_of(c.get("created_at")), text_of(c.get("body")))
    url = text_of(issue.get("html_url")) or ref
    return out, [text_of(issue.get("body"))], url, "issue %s/%s#%d" % (owner, repo, n), api


def fetch_pr(ref, top):
    host, owner, repo, n = parse_ref(ref, top)
    api = Fetch(host)
    pr = api.get("repos/%s/%s/pulls/%d" % (owner, repo, n))
    body = text_of(pr.get("body"))
    out = "# %s\n\n%s\n\n%s\n" % (text_of(pr.get("title")), text_of(pr.get("html_url")), body)
    bodies, seen = [body], set()
    for m in CLOSES_RE.finditer(body):
        o, r, num = (m.group(1), m.group(2), int(m.group(3))) if m.group(3) else (owner, repo, int(m.group(4)))
        if (o.lower(), r.lower(), num) in seen:
            continue
        seen.add((o.lower(), r.lower(), num))
        issue = api.get("repos/%s/%s/issues/%d" % (o, r, num))
        bodies.append(text_of(issue.get("body")))
        out += "\n## Closes %s/%s#%d: %s\n\n%s\n\n%s\n" % (
            o, r, num, text_of(issue.get("title")), text_of(issue.get("html_url")), text_of(issue.get("body")))
    url = text_of(pr.get("html_url")) or ref
    return out, bodies, url, "PR %s/%s#%d" % (owner, repo, n), api


def without_comments(text):
    """A requirement up to its first `## Comment by` heading: allow lines in
    comments don't count, since anyone can comment, in a fetch or in a file
    written in the same layout."""
    m = COMMENT_RE.search(text)
    return text[:m.start()] if m else text


def allow_list(texts):
    out = []
    for t in texts:
        for m in ALLOW_RE.finditer(t):
            if m.group(1) not in out:
                out.append(m.group(1))
    return out


def parse_checks(data, who="lock.sh", status="LOCK fail reason=bad-checks"):
    """[{name, command}] in the order a checks.txt lists them, blank lines
    skipped, or Exit bad-checks (status) naming the first line that isn't
    `<name>: <command>`. A name a line before already took, in any case,
    is one too: each check's log is <name>.log."""
    checks, seen = [], set()
    for i, line in enumerate(b2s(data).split("\n"), 1):
        if not line.strip():
            continue
        m = CHECK_LINE.fullmatch(line)
        if not m or "\0" in line:
            why = "isn't <name>: <command>, with a name of letters, digits, - and _"
        elif not m.group(2):
            why = "has no command"
        elif m.group(1).lower() in seen:
            why = "names a check a line before it does"
        else:
            seen.add(m.group(1).lower())
            checks.append({"name": m.group(1), "command": m.group(2)})
            continue
        raise Exit(1, "%s: %s at the base, line %d %s: %s" % (who, CHECKS_FILE, i, why, line.rstrip("\r")), status)
    return checks


def parse_protected(data):
    """The pathspecs a protected.txt lists, in order, each once: one a line,
    trimmed, blank lines and lines starting with # skipped."""
    specs = []
    for line in b2s(data).split("\n"):
        spec = line.strip()
        if spec and not spec.startswith("#") and "\0" not in spec and spec not in specs:
            specs.append(spec)
    return specs


def base_entry(top, base, path):
    """(mode, type, object id) of path, from the repo's top, in the base's
    tree, or None when the base has nothing at that path. Pathspec magic is
    off, so the path means only itself."""
    out = git(["--literal-pathspecs", "ls-tree", "-z", base, "--", path], top)
    for entry in out.split(b"\0"):
        meta, tab, name = entry.partition(b"\t")
        if tab and b2s(name) == path:
            mode, kind, oid = b2s(meta).split(" ", 2)
            return mode, kind, oid
    return None


def not_a_file(mode, kind):
    """What an entry from base_entry is when it isn't a regular file, or None
    when it is one. `git show` of a symlink gives the path it points to, so
    a symlink is no file here."""
    if kind == "blob" and mode != "120000":
        return None
    return {"tree": "a directory", "commit": "a submodule"}.get(kind, "a symlink" if mode == "120000" else "not a file")


def base_checks(top, base, who="lock.sh", status="LOCK fail reason=bad-checks"):
    """(the base's checks.txt, its checks), or (None, []) when the base has
    none. Read from the base, never the working tree: the implementer can't
    change what it's checked against."""
    entry = base_entry(top, base, CHECKS_FILE)
    if not entry:
        return None, []
    if not_a_file(entry[0], entry[1]):
        raise Exit(1, "%s: %s at the base isn't a file" % (who, CHECKS_FILE), status)
    data = git(["cat-file", "blob", entry[2]], top)
    return data, parse_checks(data, who, status)


def base_protected(top, base, who="lock.sh", status="LOCK fail reason=bad-protected"):
    """(the base's protected.txt, its pathspecs), or (None, []) when the base
    has none, read from the base as base_checks reads the check list. Exit
    status for one that isn't a file, or a pathspec git refuses: a pathspec
    that matched nothing for being malformed would protect nothing."""
    entry = base_entry(top, base, PROTECTED_FILE)
    if not entry:
        return None, []
    if not_a_file(entry[0], entry[1]):
        raise Exit(1, "%s: %s at the base isn't a file" % (who, PROTECTED_FILE), status)
    data = git(["cat-file", "blob", entry[2]], top)
    specs = parse_protected(data)
    for spec in specs:
        p = subprocess.run([git_path() or "git", "ls-files", "-z", "--with-tree=" + base, "--", spec], cwd=top,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=git_env())
        if p.returncode != 0:
            raise Exit(1, "%s: %s at the base lists a pathspec git refuses, %s: %s"
                       % (who, PROTECTED_FILE, spec, one_line(b2s(p.stderr))), status)
    return data, specs


def shallow_ends(top):
    """The commits a shallow clone's history ends at, from its shallow file;
    empty for a whole history."""
    out = git(["rev-parse", "--git-path", "shallow"], top, check=False)
    try:
        with open(os.path.join(top, b2s(out or b"").strip()), "rb") as f:
            return set(b2s(f.read()).split())
    except OSError:
        return set()


def last_change(top, base, path):
    """(the commit that last changed path, as of the base, {sha, author,
    email, date, subject}, or None if git can't say; and, when it can't
    because the history is shallow, the commit it ends at). git log takes a
    shallow clone's last commit for a root that adds every file, so a commit
    found there may not be the one: whoever made it, it's not named."""
    out = git(["--literal-pathspecs", "-c", "log.showSignature=false", "log", "-1", "--no-color",
               "--format=%H%x00%an%x00%ae%x00%aI%x00%s", base, "--", path], top, check=False)
    fields = b2s(out or b"").rstrip("\n").split("\0")
    if len(fields) != 5 or not re.fullmatch(r"[0-9a-f]{40,64}", fields[0]):
        return None, None
    if fields[0] in shallow_ends(top):
        return None, fields[0]
    return dict(zip(("sha", "author", "email", "date", "subject"), fields)), None


def base_file(top, base, path):
    """(the bytes of path at the base, its blob id, and last_change's two),
    for lock --base-file. Read from the base, never the working
    tree: what the user committed is what's locked. Exit not-on-base, or
    not-a-file for a symlink, a submodule or a directory there, or usage for
    an empty file, as --text-file refuses one; no run is made."""
    entry = base_entry(top, base, path)
    if entry is None:
        raise Exit(1, "lock.sh: %s isn't at the base %s. Commit it there first, or lock the requirement with "
                   "--text-file and accept source=agent: it then comes through you." % (path, base),
                   "LOCK fail reason=not-on-base")
    what = not_a_file(entry[0], entry[1])
    if what:
        raise Exit(1, "lock.sh: %s at the base %s is %s, not a file" % (path, base, what), "LOCK fail reason=not-a-file")
    data = git(["cat-file", "blob", entry[2]], top)
    if not data.strip():
        raise Exit(2, "lock.sh: %s at the base %s is empty; a loop with no requirement reviews against nothing"
                   % (path, base), "LOCK fail reason=usage")
    return (data, entry[2]) + last_change(top, base, path)


def parse_args(argv, flags, usage, status):
    """--flag value pairs, each of flags at most once."""
    out, i = {}, 0
    while i < len(argv):
        flag = argv[i]
        if flag not in flags or flag in out or i + 1 >= len(argv):
            raise Exit(2, "usage: " + usage, status)
        out[flag] = argv[i + 1]
        i += 2
    return out


def cmd_lock(argv):
    usage = ("lock.sh (--issue <url|n> | --pr <url|n> | --base-file <path> | --text-file <path>) "
             "[--base <rev>] [--max-rounds <n>]")
    args = parse_args(argv, ("--issue", "--pr", "--base-file", "--text-file", "--base", "--max-rounds"), usage,
                      "LOCK fail reason=usage")
    sources = [k for k in ("--issue", "--pr", "--base-file", "--text-file") if k in args]
    if len(sources) != 1:
        raise Exit(2, "usage: " + usage, "LOCK fail reason=usage")
    try:
        max_rounds = int(args.get("--max-rounds", DEFAULT_MAX_ROUNDS))
        if max_rounds < 1:
            raise ValueError
    except ValueError:
        raise Exit(2, "lock.sh: --max-rounds takes a whole number of at least 1", "LOCK fail reason=usage")
    guard = None
    if sources[0] == "--base-file":
        guard = repo_path(args["--base-file"])
        if guard is None:
            raise Exit(2, "lock.sh: --base-file takes a path in the repo, from its top, not %r" % args["--base-file"],
                       "LOCK fail reason=usage")
    need_git("LOCK fail reason=no-git")
    top = toplevel()
    if not top:
        raise Exit(1, "lock.sh: run it from inside the repo under review", "LOCK fail reason=not-a-repo")
    rev = args.get("--base", "HEAD")
    out = None if rev.startswith("-") else git(["rev-parse", "--verify", "--quiet", rev + "^{commit}"], top, check=False)
    if not out:
        raise Exit(1, "lock.sh: --base %s doesn't name a commit" % rev, "LOCK fail reason=bad-base")
    base = b2s(out).strip()
    checks_data, checks = base_checks(top, base)
    protected_data, protected = base_protected(top, base)
    if guard is not None:
        # Before the run's directory, so a file the base hasn't got makes no run.
        requirement, blob, commit, history_ends = base_file(top, base, guard)
    rdir = make_repo_dir(top)

    source = args[sources[0]]
    extra = {}
    if guard is not None:
        kind, origin, label = "base", guard, "%s at %s" % (guard, base)
        # All of it: whoever committed the file wrote its allow lines, as an
        # issue's author writes its body's.
        allow = allow_list([b2s(requirement)])
        by, fetch, note = "base", None, None
        extra = {"path": guard, "blob": blob, "commit": commit}
        if history_ends:
            extra["history_ends"] = history_ends
    elif sources[0] == "--text-file":
        try:
            with open(source, "rb") as f:
                requirement = f.read()
        except OSError as e:
            raise Exit(2, "lock.sh: can't read %s: %s" % (source, e.strerror), "LOCK fail reason=usage")
        if not requirement.strip():
            raise Exit(2, "lock.sh: %s is empty; a loop with no requirement reviews against nothing" % source,
                       "LOCK fail reason=usage")
        kind, origin, label = "text", os.path.abspath(source), "text file"
        allow = allow_list([without_comments(b2s(requirement))])
        by, fetch, note = "agent", None, None
    else:
        text, bodies, origin, label, api = (fetch_issue if sources[0] == "--issue" else fetch_pr)(source, top)
        requirement, kind, allow, by = s2b(text), sources[0][2:], allow_list(bodies), "script"
        fetch, note = api.record(), api.note()

    old = current_run(top, required=False)
    supersedes = None
    try:
        if old and not old.state.get("terminal"):
            supersedes = old.path
    except AttributeError:
        supersedes = old.path

    name = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(3)
    path = os.path.join(rdir, name)
    try:
        os.mkdir(path)
        lock = lock_value(requirement, base, allow, max_rounds, checks, guard, protected)
        write_bytes(os.path.join(path, "requirement.md"), requirement)
        if checks:
            write_bytes(os.path.join(path, "checks.txt"), checks_data)
        if protected:
            write_bytes(os.path.join(path, "protected.txt"), protected_data)
        # The scripts as they lock the run: gate.sh and verdict.sh run this
        # copy once theirs differ from it, wherever the skill sits.
        os.mkdir(os.path.join(path, "scripts"))
        for script in SCRIPT_FILES:
            with open(os.path.join(HERE, script), "rb") as f:
                write_bytes(os.path.join(path, "scripts", script), f.read())
        sid = dir_scripts_id(os.path.join(path, "scripts"))
        req = {"kind": kind, "from": origin, "label": label, "file": "requirement.md", "sha256": sha256_bytes(requirement)}
        req.update(extra)
        write_json(os.path.join(path, "lock.json"), {
            "lock": lock, "repo": top, "run": path, "created": now(), "source": by,
            "requirement": req,
            "fetch": fetch, "base": base, "allow": allow, "max_rounds": max_rounds, "supersedes": supersedes,
            "checks": checks, "protected": protected,
            "scripts": {"id": sid, "dir": "scripts", "files": list(SCRIPT_FILES)}})
        write_json(os.path.join(path, "state.json"), {
            "round": 0, "open": False, "gate_failures": 0, "rounds": {}, "terminal": None, "last": None,
            "gate_fails": []})
        run = Run(top, path)
        run.append_ledger(lock_files(run.lock))
        write_bytes(os.path.join(rdir, "current"), s2b(name + "\n"))
    except OSError:
        raise Exit(1, "REVIEW-LOOP ERROR reason=no-run-dir root=%s" % os.path.dirname(rdir))
    lines = [note] if note else []
    if supersedes:
        lines.append("lock.sh: supersedes %s, which never reached a terminal line; its files stay" % supersedes)
    if guard is not None:
        c = extra["commit"]
        if c:
            changed = ("last changed in commit %s by %s <%s> on %s: %s"
                       % (c["sha"], c["author"], c["email"], c["date"], c["subject"]))
        elif extra.get("history_ends"):
            changed = ("git can't name the commit that last changed it: this clone is shallow, and its history ends "
                       "at commit %s, where every file looks added" % extra["history_ends"])
        else:
            changed = "git can't name the commit that last changed it"
        lines.append("lock.sh: locks %s (blob %s), %s" % (label, extra["blob"], changed))
    for a in allow:
        if by == "agent":
            lines.append("lock.sh: allows %s (review-loop-allow, from a file the implementer supplied: %s)" % (a, origin))
        elif by == "base":
            lines.append("lock.sh: allows %s (review-loop-allow, from %s as committed at the base)" % (a, label))
        else:
            lines.append("lock.sh: allows %s (review-loop-allow, from %s as lock.sh fetched it)" % (a, label))
    for c in checks:
        lines.append("lock.sh: locks check %s: %s" % (c["name"], c["command"]))
    for spec in protected:
        lines.append("lock.sh: protects %s" % spec)
    lines.append("lock.sh: review-loop scripts %s, copied to %s; gate.sh and verdict.sh run that copy if theirs change"
                 % (sid, os.path.join(path, "scripts")))
    raise Exit(0, *(lines + ["LOCK %s base=%s checks=%d protected=%d%s run=%s" % (
        lock[:12], base, len(checks), len(protected), api_note({"fetch": fetch}), path)]))


# --- gate ---------------------------------------------------------------

def is_test(path):
    parts = path.split("/")
    return (any(p in TEST_DIRS for p in parts[:-1])
            or any(fnmatch.fnmatchcase(parts[-1], pat) for pat in TEST_NAMES))


def is_ci(path):
    return any(path.startswith(p[:-2]) if p.endswith("/**") else path == p for p in CI_PATHS)


def is_test_config(path):
    return any(fnmatch.fnmatchcase(path.split("/")[-1], pat) for pat in TEST_CONFIG_NAMES)


def is_gate_config(path):
    return path == GATE_DIR or path.startswith(GATE_DIR + "/")


def commented(text, at):
    """Whether the line holding text[at] starts as a comment before it."""
    lead = text[text.rfind("\n", 0, at) + 1:at].lstrip()
    return lead.startswith(("//", "/*", "*")) or (lead.startswith("#") and not lead.startswith("#["))


def after_table(text, at):
    """Where the table of a .each that opens at text[at - 1] ends: past its
    closing backtick, or past the ) that closes its (, skipping strings,
    // and /* */ comments, and nested brackets. None if it doesn't end within
    20000 characters."""
    end = min(len(text), at + 20000)
    if text[at - 1] == "`":
        close = text.find("`", at, end)
        return close + 1 if close >= 0 else None
    depth, i = 1, at
    while i < end:
        c = text[i]
        if c in "'\"`":
            i += 1
            while i < end and text[i] != c:
                i += 2 if text[i] == "\\" else 1
        elif text.startswith("//", i):
            i = text.find("\n", i, end)
            if i < 0:
                return None
        elif text.startswith("/*", i):
            i = text.find("*/", i + 2, end) + 1
            if i <= 0:
                return None
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return None


def test_defs(path, data):
    """The names of the test definitions TEST_DEFS finds in a file's content,
    in order, by the file's extension; None for one it counts but can't name."""
    ext = os.path.splitext(path)[1].lower()
    text = b2s(data or b"")
    found = []
    for _, exts, pattern, naming in TEST_DEF_RES:
        if ext not in exts:
            continue
        for m in pattern.finditer(text):
            if commented(text, m.start()):
                continue
            name = None
            if naming == "group":
                name = m.group("name")
            elif naming in ("string", "each"):
                at = m.end() if naming == "string" else after_table(text, m.end())
                s = STRING_AFTER.match(text, at) if at is not None else None
                name = next((g for g in s.groups() if g is not None), None) if s else None
            elif naming == "decl":
                d = DECL_AFTER.match(text, m.end(), min(len(text), m.end() + 1000))
                name = (d.group("tick") or d.group("word")) if d else None
            found.append((m.start(), name))
    return [name for _, name in sorted(found, key=lambda x: x[0])]


def tree_changes(top, base):
    """(status, old path or None, path) per tracked change against base, and
    the untracked paths."""
    out = git(["-c", "core.quotepath=off", "diff", "--no-color", "--no-ext-diff", "--name-status", "-z", "-M", base], top)
    fields, changes, i = nul_split(out), [], 0
    while i < len(fields):
        status = fields[i]
        if status[:1] in ("R", "C"):
            changes.append((status, fields[i + 1], fields[i + 2]))
            i += 3
        else:
            changes.append((status, None, fields[i + 1]))
            i += 2
    untracked = nul_split(git(["ls-files", "-z", "--others", "--exclude-standard"], top))
    return changes, untracked


def read_file(top, path):
    full = os.path.join(top, path)
    try:
        if os.path.islink(full) or not os.path.isfile(full):
            return None
        with open(full, "rb") as f:
            return f.read()
    except OSError:
        return None


MOVE_KEPT = 0.8


def kept(before, data):
    """The share of before's non-blank lines that data keeps, in order and
    ignoring indentation. Blank lines don't count, so a new file that only
    shares imports and boilerplate with a test keeps little of it."""
    b = [l.strip() for l in before.splitlines() if l.strip()]
    a = [l.strip() for l in data.splitlines() if l.strip()]
    if not b:
        return 1.0 if not a else 0.0
    blocks = difflib.SequenceMatcher(None, b, a, autojunk=False).get_matching_blocks()
    return sum(m.size for m in blocks) / float(len(b))


def moved_from(data, sources):
    """The base content, among sources, that a new file is that test moved:
    the one it keeps the most of, if it keeps at least MOVE_KEPT of its
    non-blank lines. None if none is. The gate applies it to every new name,
    git mv or plain mv alike, and it's stricter than git's rename detection on
    purpose: a test rewritten under a new name is a deleted test."""
    best, share = None, 0.0
    for before in sources:
        if before is None or data is None:
            continue
        if before == data:
            return before
        if len(before) > (1 << 20) or len(data) > (1 << 20):
            continue
        k = kept(before, data)
        if k >= MOVE_KEPT and k > share:
            best, share = before, k
    return best


def added_lines(top, base, status, old, path, gone_tests=()):
    """The lines a change adds to path. A new file moved from a test the base
    had, by plain mv, adds only what differs from that test: a skip marker it
    carried along was there before."""
    if status == "untracked" or status.startswith("A"):
        data = read_file(top, path)
        if data is None:
            return []
        before = moved_from(data, gone_tests)
        if before is None:
            return data.splitlines()
        b, a = before.splitlines(), data.splitlines()
        ops = difflib.SequenceMatcher(None, b, a, autojunk=False).get_opcodes()
        return [line for tag, _, _, j1, j2 in ops if tag in ("replace", "insert") for line in a[j1:j2]]
    out = git(["--literal-pathspecs", "diff", "--no-color", "--no-ext-diff", "-M", "-U0", base, "--"] + ([old] if old else []) + [path], top)
    lines, in_hunk = [], False
    for line in out.split(b"\n"):
        if line.startswith(b"@@"):
            in_hunk = True
        elif in_hunk and line.startswith(b"+"):
            lines.append(line[1:])
    return lines


def tree_test_names(top):
    """Every test name test_defs finds in the tree's test files, tracked and
    untracked, as they are on disk."""
    out = git(["-c", "core.quotepath=off", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], top)
    names = set()
    for p in set(nul_split(out)):
        if is_test(p) and os.path.splitext(p)[1].lower() in TEST_DEF_EXTS:
            names.update(n for n in test_defs(p, read_file(top, p)) if n)
    return names


def integrity(top, base, changes, untracked):
    """([(kind, path)] for deleted tests, tests removed from a file, added
    skip markers, CI changes, test-runner configuration changes and changes
    to the gate's own files, and [{path, name}] for the tests at the base
    that no test file has now)."""
    findings = []
    # A rename git pairs counts as gone too: its new name must keep enough of
    # it, by the same rule as a plain mv, whatever git's own threshold said.
    gone = [p for s, o, p in changes if s.startswith("D")] + [o for s, o, p in changes if s[:1] == "R"]
    new_tests = [p for s, o, p in changes if s[:1] in ("A", "R", "C") and is_test(p)] + [p for p in untracked if is_test(p)]
    at_base = lambda p: git(["cat-file", "blob", "%s:%s" % (base, p)], top, check=False)
    gone_tests = [(p, at_base(p)) for p in gone if is_test(p)]
    moved = {}
    for path, before in gone_tests:
        dest = next((p for p in new_tests if moved_from(read_file(top, p), [before]) is not None), None)
        if dest is None:
            findings.append(("deleted-test", path))
        else:
            moved.setdefault(dest, []).append((path, before))
    # A test file at the base and in the tree, edited in place or moved,
    # with fewer definitions than it had. A file several moved into is
    # compared with all of them.
    edited_tests = [(p, at_base(p)) for s, o, p in changes if s[:1] in ("M", "T") and is_test(p)]
    for path, sources in [(p, [(p, before)]) for p, before in edited_tests] + sorted(moved.items()):
        had = sum(len(test_defs(src, before)) for src, before in sources)
        if had and len(test_defs(path, read_file(top, path))) < had:
            findings.append(("removed-test", path))
    sources = [before for _, before in gone_tests]
    edited = [(s, o, p) for s, o, p in changes if not s.startswith("D")] + [("untracked", None, p) for p in untracked]
    for s, o, p in edited:
        if is_test(p) and any(SKIP_RE.search(b2s(line)) for line in added_lines(top, base, s, o, p, sources)):
            findings.append(("skip-marker", p))
    touched = [x for s, o, p in changes for x in (o, p) if x] + untracked
    for kind, match in (("ci-config", is_ci), ("test-config", is_test_config), ("gate-config", is_gate_config)):
        for p in touched:
            if match(p) and (kind, p) not in findings:
                findings.append((kind, p))
    # The names at the base, in each test file the change touched, that no
    # test file in the tree defines now. They don't block: a count misses a
    # test deleted beside a new one, so the reviewer gets them by name.
    candidates, seen = [], set()
    for path, before in edited_tests + gone_tests:
        for name in test_defs(path, before):
            if name and (path, name) not in seen:
                seen.add((path, name))
                candidates.append({"path": path, "name": name})
    now = tree_test_names(top) if candidates else set()
    return findings, [c for c in candidates if c["name"] not in now]


def requirement_findings(top, lk, changes):
    """[("requirement", path)] when the requirement lock.sh read from the
    base (--base-file) is changed or gone in the tree, else []. It's what
    git's diff against the base reports for the path: changed, removed,
    retyped or renamed away. And what's on disk, which git doesn't look at
    for a path marked assume-unchanged or skip-worktree: no regular file
    there, or one whose bytes are the base's blob neither as they are nor
    as git would store them, through its filters and attributes. A sparse
    checkout's absent file is the exception: git marks it skip-worktree and
    holds it as the index has it, which the diff has already checked."""
    path = guarded_path(lk)
    if path is None:
        return []
    if any(p == path or (o == path and s[:1] == "R") for s, o, p in changes):
        return [("requirement", path)]
    full = os.path.join(top, path)
    try:
        regular = stat.S_ISREG(os.lstat(full).st_mode)
    except OSError:
        regular = False
        if not os.path.lexists(full):
            out = git(["--literal-pathspecs", "ls-files", "-z", "-t", "--", path], top, check=False)
            if out and out.startswith(b"S "):
                return []
    blob = lk["requirement"]["blob"]
    for how in ("--no-filters", "--path=" + path):
        out = git(["hash-object", how, "--", path], top, check=False) if regular else None
        if out is not None and b2s(out).strip() == blob:
            return []
    return [("requirement", path)]


def protected_findings(top, base, specs, changes, untracked):
    """[("protected", path)] for each path the change added, changed or
    removed, tracked or untracked, that one of the protected pathspecs
    matches, at the base or in the tree."""
    if not specs:
        return []
    matched = set()
    for args in (["ls-files", "-z", "--with-tree=" + base, "--"], ["ls-files", "-z", "--others", "--exclude-standard", "--"]):
        matched.update(nul_split(git(args + specs, top)))
    touched = []
    for p in [x for s, o, p in changes for x in (o, p) if x] + untracked:
        if p in matched and p not in touched:
            touched.append(p)
    return [("protected", p) for p in touched]


def gate_findings(top, base, lk):
    """(changes, untracked, findings, gone_tests) for the tree as it is:
    the integrity gate's findings, the guarded requirement's first, each
    {kind, path, allowed}. The allow lines cover any kind but requirement:
    a requirement can't allow its own rewriting."""
    changes, untracked = tree_changes(top, base)
    found, gone_tests = integrity(top, base, changes, untracked)
    found = (requirement_findings(top, lk, changes) + found
             + protected_findings(top, base, lk.get("protected") or [], changes, untracked))
    allow = allowed_paths(top, base, lk.get("allow", []))
    findings = [{"kind": k, "path": p, "allowed": k != "requirement" and p in allow} for k, p in found]
    return changes, untracked, findings, gone_tests


def allowed_paths(top, base, specs):
    if not specs:
        return set()
    paths = set()
    for args in (["ls-files", "-z", "--with-tree=" + base, "--"], ["ls-files", "-z", "--others", "--exclude-standard", "--"]):
        out = git(args + specs, top, check=False)
        paths.update(nul_split(out or b""))
    return paths


def changed_listing(top, base):
    tracked = b2s(git(["-c", "core.quotepath=off", "diff", "--no-color", "--no-ext-diff", "--name-status", base], top))
    untracked = b2s(git(["-c", "core.quotepath=off", "ls-files", "--others", "--exclude-standard"], top))
    return (tracked.rstrip("\n") or "(none)"), (untracked.rstrip("\n") or "(none)")


# --- the project's checks -----------------------------------------------

def check_timeout(status="GATE fail reason=usage"):
    """REVIEW_LOOP_CHECK_TIMEOUT, in whole seconds, or the default; Exit
    usage for anything else."""
    raw = os.environ.get("REVIEW_LOOP_CHECK_TIMEOUT", "")
    if raw == "":
        return DEFAULT_CHECK_TIMEOUT
    if not re.fullmatch(r"[0-9]+", raw) or int(raw) < 1:
        raise Exit(2, "gate.sh: REVIEW_LOOP_CHECK_TIMEOUT is a whole number of seconds, at least 1, not %r" % raw,
                   status)
    return int(raw)


def kill_group(pgid):
    try:
        os.killpg(pgid, signal.SIGKILL)
    except OSError:
        pass


class Signalled(BaseException):
    """The gate was told to stop, by SIGTERM or SIGHUP, while a check ran:
    raised so the check's group is killed on the way out. main() then dies
    of the same signal."""

    def __init__(self, signum):
        BaseException.__init__(self)
        self.signum = signum


def signalled(signum, frame):
    raise Signalled(signum)


def run_check(command, top, log, limit):
    """(exit status, timed out) of one check: bash -c from the repo's top,
    stdin closed, stdout and stderr to log, in a process group of its own.
    At the limit, once it ends, or when the gate itself is stopped by
    SIGINT, SIGTERM or SIGHUP, that whole group is killed, so nothing in its
    process group is left running to write in the tree once the gate has
    fingerprinted it or is gone. A process it started in a session of its
    own, by setsid say, isn't in that group and escapes; and a SIGKILL to
    the gate can't be caught, and leaves the group running. A signal's
    death reads as 128 + its number, as in a shell."""
    with open(log, "wb") as out:
        p, timed_out = None, False
        try:
            try:
                p = subprocess.Popen(["bash", "-c", command], cwd=top, stdin=subprocess.DEVNULL, stdout=out,
                                     stderr=subprocess.STDOUT, start_new_session=True)
            except OSError as e:
                out.write(s2b("gate.sh: can't run bash: %s\n" % e))
                return 127, False
            p.wait(timeout=limit)
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            if p is not None:
                kill_group(p.pid)
                p.wait()
    return (128 - p.returncode if p.returncode < 0 else p.returncode), timed_out


def log_tail(path):
    """The log's last CHECK_TAIL_LINES lines, from at most its last 64 KiB."""
    with open(path, "rb") as f:
        f.seek(0, os.SEEK_END)
        f.seek(max(0, f.tell() - (1 << 16)))
        lines = f.read().decode("utf-8", "replace").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return [l.rstrip("\r") for l in lines[-CHECK_TAIL_LINES:]]


def run_checks(logs, top, checks, limit):
    """Each check in order, every one even after one fails: [{name, command,
    outcome, exit, seconds, tail}], outcome pass, fail, timeout, unavailable
    or absent. Logs go to <logs>/<name>.log: a round's checks/, or --check's
    temp directory."""
    os.makedirs(logs, exist_ok=True)
    results = []
    # Not a signal the gate was started ignoring, as under nohup: that one
    # stays ignored, as Python leaves an ignored SIGINT.
    handled = [s for s in (signal.SIGTERM, signal.SIGHUP) if signal.getsignal(s) != signal.SIG_IGN]
    before = [signal.signal(s, signalled) for s in handled]
    try:
        for c in checks:
            if c["command"] == "absent":
                results.append({"name": c["name"], "command": "absent", "outcome": "absent"})
                continue
            log = os.path.join(logs, c["name"] + ".log")
            start = time.monotonic()
            code, timed_out = run_check(c["command"], top, log, limit)
            outcome = ("timeout" if timed_out else "pass" if code == 0
                       else "unavailable" if code in CHECK_UNAVAILABLE else "fail")
            results.append({"name": c["name"], "command": c["command"], "outcome": outcome,
                            "exit": None if timed_out else code, "seconds": round(time.monotonic() - start, 2),
                            "tail": log_tail(log)})
    finally:
        for s, h in zip(handled, before):
            signal.signal(s, h)
    return results


def check_line(r, limit):
    if r["outcome"] == "timeout":
        return "check %s timeout %ds" % (r["name"], limit)
    if r["outcome"] == "unavailable":
        return "check %s unavailable exit %d" % (r["name"], r["exit"])
    return "check %s exit %d" % (r["name"], r["exit"])


def path_state(top, path):
    """What's at path now. The mtime counts, so a check that rewrites a
    file with the bytes it already had, one the implementer's own test run
    left say, still wrote it."""
    full = os.path.join(top, path)
    try:
        st = os.lstat(full)
        if stat.S_ISLNK(st.st_mode):
            return "link %d %s" % (st.st_mtime_ns, os.readlink(full))
        if not stat.S_ISREG(st.st_mode):
            return "other"
        return "%d %d %s" % (1 if st.st_mode & 0o111 else 0, st.st_mtime_ns, sha256_file(full))
    except OSError:
        return "missing"


def dirty_paths(top):
    """{path: what's there} for each path git status lists: tracked files
    that differ from HEAD, and untracked files, one by one. Ignored ones
    don't show, as everywhere else."""
    out = git(["-c", "core.quotepath=off", "status", "--porcelain", "-z", "--untracked-files=all"], top)
    fields, paths, i = out.split(b"\0"), [], 0
    while i < len(fields):
        entry, i = fields[i], i + 1
        if len(entry) < 4:
            continue
        paths.append(b2s(entry[3:]))
        if b"R" in entry[:2] or b"C" in entry[:2]:  # then the path it came from
            paths.append(b2s(fields[i]))
            i += 1
    return dict((p, path_state(top, p)) for p in paths)


def left_state(top, after, path):
    """What's at path for the record of what the checks left: its
    dirty_paths state, or "missing" for an untracked file that's gone,
    which git status no longer lists. None for one that's as HEAD has it."""
    if path in after:
        return after[path]
    return None if os.path.lexists(os.path.join(top, path)) else "missing"


def written_paths(top, before, after, earlier):
    """The paths the checks wrote or removed: those that appeared, changed
    or went between two dirty_paths, before and after this gate's checks
    (one listed in only one of them differs from HEAD in only one), and
    those an earlier gate's checks in this run wrote or removed, {path: what
    they left}, that are still as they left them. So what a failing gate's
    checks left stays named in the gate that passes, though its checks don't
    touch it again."""
    now = set(p for p in set(before) | set(after) if before.get(p) != after.get(p))
    now.update(p for p, left in earlier.items() if left_state(top, after, p) == left)
    return sorted(now)


def code_span(text):
    """text as a Markdown code span, whatever backticks it holds."""
    fence = "`" * (max([len(r) for r in re.findall(r"`+", text)] + [0]) + 1)
    pad = " " if text.startswith("`") or text.endswith("`") else ""
    return fence + pad + text + pad + fence


def checks_section(run, n, results):
    if not results:
        return None
    rows = []
    for r in results:
        if r["outcome"] == "absent":
            rows.append("- `%s`: absent, not run" % r["name"])
        else:
            rows.append("- `%s`: %s, exit %d, %ss" % (r["name"], code_span(r["command"]), r["exit"], r["seconds"]))
    return ("## Checks the gate ran\n\n"
            "gate.sh ran the project's own checks, as `%s` at the base lists them and lock.sh locked them, "
            "from the repo's top, before this round:\n\n%s\n\n"
            "Each one's output is in `%s`. That shows what these commands printed and how they exited; "
            "it doesn't stand in for your own run: run the tests yourself."
            % (CHECKS_FILE, "\n".join(rows), run.round_file(n, "checks") + "/<name>.log"))


def written_section(written):
    if not written:
        return None
    return ("## Written by the checks\n\n"
            "The checks wrote these paths, in this gate or an earlier one of this review, and each is still "
            "as they left it. `.gitignore` doesn't cover them:\n\n%s\n\n"
            "They're part of the tree under review, which passed the integrity gate. "
            "Judge each as you would a change your own test run makes in the repo: a file it leaves behind, "
            "or a test or source file it rewrites."
            % "\n".join("- %s" % code_span(p) for p in written))


def removed_section(removed):
    if not removed:
        return None
    return ("## Removed by the checks\n\n"
            "The checks removed these paths, in this gate or an earlier one of this review, and they're still gone. "
            "`.gitignore` doesn't cover them:\n\n%s\n\n"
            "They're gone from the tree under review. Judge each removal as you would one your own test run makes."
            % "\n".join("- %s" % code_span(p) for p in removed))


INSTRUCTIONS = """Use the requirement and file list above as given. Don't fetch the PR or issue. Don't modify the working tree. Don't download, install or fetch anything to make the tests run: setting up the environment is the user's call, and a dependency meant for a private index, fetched from a public one, can be someone else's package under the same name. Tests that can't run are Cannot determine."""


def allowed_section(lk, findings):
    """What the gate let through on the lock's allow lines, where those lines
    came from, and what the reviewer checks; None if the lock has none."""
    specs = lk.get("allow") or []
    if not specs:
        return None
    allowed = ["- %s `%s`" % (f["kind"], f["path"]) for f in findings if f["allowed"]]
    if lk.get("source") == "script":
        origin = "They came from %s, as lock.sh fetched it." % lk["requirement"]["label"]
    elif lk.get("source") == "base":
        origin = ("They came from %s, the file as committed at the base, which lock.sh read itself."
                  % lk["requirement"]["label"])
    else:
        origin = ("They came through the implementer: it wrote the file lock.sh locked, "
                  "so they aren't from lock.sh's own fetch, and the implementer could have written them itself.")
    return ("## Allowed by review-loop-allow\n\n"
            "The integrity gate let these findings through, on the requirement's `review-loop-allow:` lines:\n\n%s\n\n"
            "The lock's allow pathspecs: %s. %s\n\n"
            "For each allowed finding, check that the requirement asks for that change. "
            "One the requirement doesn't ask for is an **error** finding."
            % ("\n".join(allowed) or "(none this round)", ", ".join("`%s`" % s for s in specs), origin))


def gone_section(gone_tests):
    if not gone_tests:
        return None
    return ("## Tests gone since the base\n\n"
            "These tests were at the base, and no test file in the tree defines them now:\n\n%s\n\n"
            "For each, say which line of the requirement asks for that test to go or change. "
            "One no line asks for, with nothing in the tree that checks what it checked, is an **error** finding."
            % "\n".join("- `%s`, in `%s`" % (g["name"], g["path"]) for g in gone_tests))


def build_prompt(run, n, reviewer, notes, base, findings=(), gone_tests=(), results=(), written=(), removed=()):
    lk = run.lock
    req = lk["requirement"]
    with open(run.file("requirement.md"), "rb") as f:
        requirement = b2s(f.read()).rstrip("\n")
    tracked, untracked = changed_listing(run.top, base)
    invoke = ("$" if reviewer == "codex" else "/") + "test-first-code-review"
    # An issue's or PR's URL goes on the first line; a base file's path
    # doesn't, so the reviewer takes the requirement from below.
    if req["kind"] in ("issue", "pr"):
        invoke += " " + req["from"]
    if req["kind"] == "text":
        source = "as the implementer gave it"
    elif req["kind"] == "base":
        source = "%s, the file as committed at the base, as lock.sh read it" % req["label"]
    else:
        source = "%s, as lock.sh fetched it" % req["label"]
    if api_note(lk):
        source += ", from %s, not the host's usual API" % lk["fetch"]["api"]
    parts = [
        invoke,
        "Before anything else, load the test-first-code-review skill (in Claude Code, with the Skill tool) and follow it. If you can't, say so at the top of your report.",
        "The implementation under review is the working tree at %s, uncommitted changes included. This is round %d." % (run.top, n),
        "Then, before you run anything in the repo, run this from its root, and keep the sha256 it prints:\n\n    %s"
        % fingerprint_command(),
        "## Requirement (%s)\n\n%s" % (source, requirement),
        "## Changed files (working tree vs %s)\n\nTracked, from `git diff --name-status %s`:\n\n%s\n\n"
        "Untracked, from `git ls-files --others --exclude-standard`:\n\n%s" % (base, base[:12], tracked, untracked),
    ]
    parts += [s for s in (checks_section(run, n, results), written_section(written), removed_section(removed),
                          allowed_section(lk, findings), gone_section(gone_tests)) if s]
    if notes is not None:
        parts.append("## The implementer's claims since the last round\n\n%s\n\nReview again from scratch; don't trust the lists above."
                     % notes.rstrip("\n"))
    parts += [
        INSTRUCTIONS,
        "Your report goes to `%s`, outside the repo, and report.sh is the only way to write it: never write that file, "
        "or a copy of the report, any other way, and don't give the report in your final message. When your review "
        "is done, run this from the repo's root, in one shell command, with your complete report in place of the "
        "middle line, and in place of `<test-first-code-review's report.sh>` the path of that skill's "
        "scripts/report.sh, as its SKILL.md gives it (section 5): your report goes through it first, which adds its "
        "report block, and this run's report.sh reads that block:\n\n"
        "    bash <test-first-code-review's report.sh> <<'REVIEW_LOOP_REPORT' | %s\n"
        "    <your complete report>\n    REVIEW_LOOP_REPORT\n\n"
        "report.sh checks the report's shape and writes it, and its last line is one status line. If it refuses "
        "the report, test-first-code-review's report.sh among the reasons, look again at what it names and run it again: until the implementer records this round, a report you "
        "send again replaces the one before. Your final message is that status line alone, exactly as report.sh "
        "printed it, whether it wrote the report or refused it. Outside a temp directory, write nothing anywhere "
        "else." % (run.round_file(n, "report.md"), report_command(run)),
        "Start your report with these two lines, the verdict being exactly one of the four, then on the line after the verdict `Tree: <the sha256 fingerprint.sh printed>`, then your test runs, requirement claims and findings:\n\n"
        "## Verdict\nMeets requirement | Meets requirement, fixes required | Does not meet requirement | Cannot determine — one-line reason",
    ]
    return "\n\n".join(parts) + "\n"


def terminal_line(run, top):
    """The line a run ended on, printed again. A PASS is for the tree it
    passed: once the tree has changed since, it's STALE, as verify.sh says, so
    an edit after a pass never ends on a PASS line."""
    st = run.state
    line = st["terminal"]
    if line.startswith("REVIEW-LOOP PASS "):
        passed = (st["rounds"].get(str(st["round"])) or {}).get("tree")
        if fingerprint(top) != passed:
            return run.line("REVIEW-LOOP STALE round=%d" % st["round"])
    return line


def report_command(run):
    """The command the reviewer writes its report with: the run's copy of
    report.sh, or, in a run locked before the copy held one, this one. Like
    fingerprint_command, it names the git the scripts use."""
    copy = run.file("scripts", "report.sh")
    cmd = "bash " + shlex.quote(copy if os.path.isfile(copy) else os.path.join(HERE, "report.sh"))
    gp = git_path()
    return cmd if gp in (None, "git") else "REVIEW_LOOP_GIT=%s %s" % (shlex.quote(gp), cmd)


def fingerprint_command():
    """The command the reviewer fingerprints the tree with. When the scripts
    use a git other than the one on PATH, it names it, so the reviewer, which
    doesn't share the implementer's environment, fingerprints with the same."""
    cmd = "bash " + shlex.quote(FINGERPRINT)
    gp = git_path()
    return cmd if gp in (None, "git") else "REVIEW_LOOP_GIT=%s %s" % (shlex.quote(gp), cmd)


def env_harness():
    """The harness these scripts run under, from the environment, as
    test-first-code-review's report.sh reads its HARNESS: Claude Code sets
    CLAUDECODE=1 in the commands it runs; for Codex it reads CODEX_THREAD_ID
    or CODEX_SESSION_ID, the names Codex's source gives its commands, not yet
    checked in a running Codex; neither, or both, is unknown."""
    claude = os.environ.get("CLAUDECODE") == "1"
    codex = bool(os.environ.get("CODEX_THREAD_ID") or os.environ.get("CODEX_SESSION_ID"))
    return "claude-code" if claude and not codex else "codex" if codex and not claude else "unknown"


def stop(run, reason, *before, word="STOPPED"):
    """End the run from the gate, STOPPED or BLOCKED. round= is the last
    round reviewed: a round gated but not reviewed yet closes unreviewed."""
    st = run.state
    if st["open"]:
        st["open"], st["round"] = False, st["round"] - 1
    line = run.line("REVIEW-LOOP %s round=%d reason=%s" % (word, st["round"], reason))
    st["terminal"] = st["last"] = line
    run.save()
    raise Exit(1, *(list(before) + [line]))


def cmd_gate(argv):
    if argv == ["--version"]:
        raise Exit(0, "review-loop scripts %s" % dir_scripts_id(HERE))
    if "--check" in argv:
        at = argv.index("--check")
        return cmd_check(argv[:at] + argv[at + 1:])
    usage = "gate.sh [--reviewer claude|codex] [--mode subagent|herdr] [--notes <file>]"
    args = parse_args(argv, ("--reviewer", "--mode", "--notes"), usage, "GATE fail reason=usage")
    reviewer = args.get("--reviewer", "claude")
    mode = args.get("--mode", "subagent")
    if reviewer not in ("claude", "codex") or mode not in ("subagent", "herdr"):
        raise Exit(2, "usage: " + usage, "GATE fail reason=usage")
    # Herdr mode only inside a Herdr pane, as detect.sh finds one: Herdr
    # sets HERDR_ENV=1 there.
    if mode == "herdr" and os.environ.get("HERDR_ENV") != "1":
        raise Exit(2, "gate.sh: --mode herdr, and this isn't a Herdr pane: HERDR_ENV isn't 1, so detect.sh "
                   "prints standalone here", "GATE fail reason=usage")
    harness = env_harness()
    notes = None
    if "--notes" in args:
        try:
            with open(args["--notes"], "rb") as f:
                notes = b2s(f.read())
        except OSError as e:
            raise Exit(2, "gate.sh: can't read %s: %s" % (args["--notes"], e.strerror), "GATE fail reason=usage")
    need_git("REVIEW-LOOP ERROR reason=no-git")
    top = toplevel()
    if not top:
        raise Exit(1, "REVIEW-LOOP ERROR reason=no-run-dir (not in a git repo)")
    run = checked_run(top)
    st, lk = run.state, run.lock
    if st.get("terminal"):
        raise Exit(1, terminal_line(run, top))
    checks = lk.get("checks") or []
    limit = check_timeout() if any(c["command"] != "absent" for c in checks) else None
    # The tree before the checks: for the reprint and the no-change rule.
    fp = fingerprint(top)
    asked = sha256_bytes(s2b(reviewer + "\0" + (notes if notes is not None else "\0none")
                             + ("" if mode == "subagent" else "\0mode=" + mode)
                             + ("" if harness == "unknown" else "\0harness=" + harness)))
    if (st["open"] and st.get("gate_tree") == fp and st.get("gate_args") == asked
            and os.path.isfile(run.round_file(st["round"], "prompt.md"))):
        raise Exit(0, st["gate_line"])
    n = st["round"] if st["open"] else st["round"] + 1
    last = st["rounds"].get(str(n - 1))
    unchanged = lambda tree: last and last["outcome"] == "CONTINUE" and last["tree"] == tree
    try:
        if unchanged(fp):
            stop(run, "no-change")
        if n > lk["max_rounds"]:
            stop(run, "max-rounds")

        base = lk["base"]
        changes, untracked, findings, gone_tests = gate_findings(top, base, lk)
        lines = ["allowed %s %s" % (f["kind"], f["path"]) for f in findings if f["allowed"]]
        blocking = [f for f in findings if not f["allowed"]]
        # Round n is gated afresh: nothing from an earlier gate of it stays.
        for name in ("gate.json", "prompt.md"):
            try:
                os.remove(run.round_file(n, name))
            except OSError:
                pass
        if os.path.isdir(run.round_file(n, "checks")):
            for name in os.listdir(run.round_file(n, "checks")):
                os.remove(run.round_file(n, os.path.join("checks", name)))
        if st["open"]:
            st["open"], st["round"] = False, n - 1

        def failed(kind, count, tree_now, when):
            """Keep a gate that failed in state.json, with the lines it
            printed before its status line: a gate failing before the
            checks writes no gate.json, and the next gate of the round
            replaces the one it does write. verify.sh --report reads them."""
            st.setdefault("gate_fails", []).append({
                "round": n, "reason": kind, "findings": count, "lines": list(lines), "tree": tree_now,
                "time": when, "mode": mode, "harness": harness, "scripts": dir_scripts_id(HERE), "called": CALLED})

        def fail(kind, count, tree_now, when):
            failed(kind, count, tree_now, when)
            st["gate_failures"] = st.get("gate_failures", 0) + 1
            if st["gate_failures"] >= GATE_FAILURES_TO_STOP:
                stop(run, kind, *lines)
            run.save()
            raise Exit(1, *(lines + ["GATE fail reason=%s findings=%d" % (kind, count)]))

        if blocking:
            lines += ["%s %s" % (f["kind"], f["path"]) for f in blocking]
            fail("integrity", len(blocking), fp, now())

        # Only once the integrity gate passes: the project's checks, on the
        # tree as it is. What they write is part of the round's tree.
        os.makedirs(run.file("round-%d" % n), exist_ok=True)
        results, written, removed, tree, after_checks = [], [], [], fp, []
        if checks:
            before = dirty_paths(top)
            results = run_checks(run.round_file(n, "checks"), top, checks, limit)
            after = dirty_paths(top)
            earlier = st.get("checks_wrote") if isinstance(st.get("checks_wrote"), dict) else {}
            touched = written_paths(top, before, after, earlier)
            # Saved with the state, pass or fail, for the gates after this one.
            st["checks_wrote"] = dict((p, s) for p, s in ((p, left_state(top, after, p)) for p in touched) if s)
            removed = [p for p in touched if not os.path.lexists(os.path.join(top, p))]
            written = [p for p in touched if p not in removed]
            tree = fingerprint(top)
            if tree != fp:
                # The checks run code from the tree, so they can do what the
                # gate stops a change doing. The integrity gate again, on the
                # tree they left: the round's, which the record names.
                changes, untracked, findings, gone_tests = gate_findings(top, base, lk)
                lines = ["allowed %s %s" % (f["kind"], f["path"]) for f in findings if f["allowed"]]
                after_checks = [f for f in findings if not f["allowed"]]
        head = git(["rev-parse", "--verify", "--quiet", "HEAD"], top, check=False)
        record = {
            "round": n, "time": now(), "head": b2s(head).strip() if head else None, "tree": tree,
            "base": base, "lock": lk["lock"], "reviewer": reviewer, "mode": mode, "harness": harness,
            "scripts": dir_scripts_id(HERE), "called": CALLED,
            "changed": [{"status": s, "from": o, "path": p} if o else {"status": s, "path": p} for s, o, p in changes]
            + [{"status": "untracked", "path": p} for p in untracked],
            "findings": findings, "gone_tests": gone_tests}
        if checks:
            record.update({"tree_before_checks": fp, "checks": results, "written_by_checks": written,
                           "removed_by_checks": removed})
        write_json(run.round_file(n, "gate.json"), record)
        red = [r for r in results if r["outcome"] in ("fail", "timeout", "unavailable")]
        if red:
            # gate.json and the logs stay, for the implementer to read; no
            # prompt.md, so the round isn't open. What a red check wrote, the
            # next gate's integrity gate sees before its checks run.
            lines += ["gate.sh: the checks' output is in %s/" % run.round_file(n, "checks")]
            lines += [check_line(r, limit) for r in red]
            if any(r["outcome"] == "unavailable" for r in red):
                failed("checks-unavailable", len(red), tree, record["time"])
                stop(run, "checks-unavailable", *lines, word="BLOCKED")
            fail("checks", len(red), tree, record["time"])
        if after_checks:
            lines += ["gate.sh: the checks changed the tree; the integrity gate, run again on what they left, found:"]
            lines += ["%s %s" % (f["kind"], f["path"]) for f in after_checks]
            fail("integrity", len(after_checks), tree, record["time"])
        # The tree the checks left is the one the last round reviewed.
        if unchanged(tree):
            stop(run, "no-change")

        write_bytes(run.round_file(n, "prompt.md"),
                    s2b(build_prompt(run, n, reviewer, notes, base, findings, gone_tests, results, written, removed)))
        line = "GATE pass round=%d tree=%s allowed=%d source=%s%s prompt=%s report=%s" % (
            n, tree[:12], sum(1 for f in findings if f["allowed"]), lk["source"], api_note(lk),
            run.round_file(n, "prompt.md"), run.round_file(n, "report.md"))
        st.update({"round": n, "open": True, "gate_failures": 0, "gate_tree": tree, "gate_args": asked, "gate_line": line,
                   "gate_mode": mode, "gate_harness": harness})
        run.save()
        raise Exit(0, *(lines + [line]))
    except OSError:
        raise Exit(1, run.line("REVIEW-LOOP ERROR reason=no-run-dir root=%s" % os.path.dirname(os.path.dirname(run.path))))


# --- gate --check -------------------------------------------------------

CHECK_ENV = "REVIEW_LOOP_CHECK_DIR"


def check_status(reason, count=0):
    return "GATE fail mode=check reason=%s findings=%d" % (reason, count)


def check_dir(top):
    """--check's temp directory: the one gate.sh made for the scripts at the
    base, if it made one, else a new one. Never inside the repo or .git/."""
    given = os.environ.get(CHECK_ENV)
    path = given if given and os.path.isdir(given) else None
    try:
        path = path or tempfile.mkdtemp(prefix="review-loop-check-")
    except OSError as e:
        raise Exit(1, "gate.sh: can't make a temp directory: %s" % e.strerror, check_status("usage"))
    real = os.path.realpath(path)
    if any(inside(real, d) for d in [os.path.realpath(top)] + git_dirs(top)):
        raise Exit(1, "gate.sh: the temp directory %s is inside the repo; set TMPDIR to a directory outside it" % path,
                   check_status("usage"))
    return path


def cmd_check(argv):
    """gate.sh --check: the integrity gate and the project's checks on the
    working tree, against the merge base of <rev> and HEAD, by the rules at
    <rev>: its checks.txt and protected.txt, and with --requirement, that
    file's allow lines and the guard on it. No run: it reads no lock or
    state, applies no round rule, and writes only in a temp directory."""
    usage = "gate.sh --check --base <rev> [--requirement <path>]"
    args = parse_args(argv, ("--base", "--requirement"), usage, check_status("usage"))
    if "--base" not in args:
        raise Exit(2, "usage: " + usage, check_status("usage"))
    req = None
    if "--requirement" in args:
        req = repo_path(args["--requirement"])
        if req is None:
            raise Exit(2, "gate.sh: --requirement takes a path in the repo, from its top, not %r" % args["--requirement"],
                       check_status("usage"))
    need_git(check_status("usage"))
    top = toplevel()
    if not top:
        raise Exit(2, "gate.sh: run --check from inside the repo under review", check_status("usage"))
    rev = args["--base"]
    out = None if rev.startswith("-") else git(["rev-parse", "--verify", "--quiet", rev + "^{commit}"], top, check=False)
    if not out:
        raise Exit(2, "gate.sh: --base %s doesn't name a commit" % rev, check_status("usage"))
    sha = b2s(out).strip()
    lines = []
    said = git(["-c", "log.showSignature=false", "log", "-1", "--no-color", "--format=%aI%x00%an%x00%s", sha], top)
    date, author, subject = (b2s(said).rstrip("\n").split("\0") + ["", "", ""])[:3]
    say("check: base %s %s %s %s" % (sha, date, author, subject))
    mb = git(["merge-base", sha, "HEAD"], top, check=False)
    if not mb:
        raise Exit(1, "gate.sh: no merge base between %s and HEAD: the checkout needs the history that joins them. "
                   "In a shallow clone, fetch more of it (git fetch --unshallow, or fetch-depth: 0 in a CI checkout)."
                   % sha, check_status("no-base"))
    mb = b2s(mb).strip()
    n = int(b2s(git(["rev-list", "--count", mb + "..HEAD"], top)).strip() or 0)
    say("check: %d commit%s from the merge base to HEAD%s"
        % (n, "" if n == 1 else "s", "" if mb == sha else " (merge base %s)" % mb))

    # The rules, all as they are at <rev>: never the tree's.
    _, checks = base_checks(top, sha, "gate.sh", check_status("checks-unavailable", 1))
    _, protected = base_protected(top, sha, "gate.sh", check_status("usage"))
    lk = {"protected": protected, "allow": []}
    if req is not None:
        entry = base_entry(top, sha, req)
        if entry is None:
            say("gate.sh: %s isn't at %s, so nothing is allowed and nothing guards it" % (req, sha))
        else:
            what = not_a_file(entry[0], entry[1])
            if what:
                raise Exit(1, "gate.sh: %s at %s is %s, not a file" % (req, sha, what), check_status("not-a-file"))
            data = git(["cat-file", "blob", entry[2]], top)
            lk.update({"source": "base", "requirement": {"path": req, "blob": entry[2]},
                       "allow": allow_list([b2s(data)])})
            for a in lk["allow"]:
                say("check: allows %s (review-loop-allow, from %s as committed at %s)" % (a, req, sha))
    for spec in protected:
        say("check: protects %s" % spec)
    limit = check_timeout(check_status("usage")) if any(c["command"] != "absent" for c in checks) else None
    tmp = check_dir(top)
    say("gate.sh: this check writes only in %s" % tmp)

    fp = fingerprint(top)
    _, _, findings, gone_tests = gate_findings(top, mb, lk)
    lines += ["allowed %s %s" % (f["kind"], f["path"]) for f in findings if f["allowed"]]
    blocking = [f for f in findings if not f["allowed"]]
    if blocking:
        lines += ["%s %s" % (f["kind"], f["path"]) for f in blocking]
        raise Exit(1, *(lines + [check_status("integrity", len(blocking))]))

    results, after_checks, tree = [], [], fp
    if checks:
        before = dirty_paths(top)
        results = run_checks(os.path.join(tmp, "checks"), top, checks, limit)
        after = dirty_paths(top)
        touched = written_paths(top, before, after, {})
        lines.append("gate.sh: the checks' output is in %s/" % os.path.join(tmp, "checks"))
        for p in touched:
            lines.append("%s %s" % ("written-by-checks" if os.path.lexists(os.path.join(top, p)) else "removed-by-checks", p))
        tree = fingerprint(top)
        if tree != fp:
            # Run again on what the checks left, and said whatever the checks
            # did: no later gate is there to catch what a red check left.
            _, _, findings, gone_tests = gate_findings(top, mb, lk)
            lines = [l for l in lines if not l.startswith("allowed ")]
            lines = ["allowed %s %s" % (f["kind"], f["path"]) for f in findings if f["allowed"]] + lines
            after_checks = [f for f in findings if not f["allowed"]]
    for g in gone_tests:
        lines.append("gate.sh: %s, in %s, was at the base, and no test file defines it now" % (g["name"], g["path"]))
    red = [r for r in results if r["outcome"] in ("fail", "timeout", "unavailable")]
    lines += [check_line(r, limit) for r in red]
    if after_checks:
        lines.append("gate.sh: the checks changed the tree; the integrity gate, run again on what they left, found:")
        lines += ["%s %s" % (f["kind"], f["path"]) for f in after_checks]
    count = len(red) + len(after_checks)
    if any(r["outcome"] == "unavailable" for r in red):
        raise Exit(1, *(lines + [check_status("checks-unavailable", count)]))
    if red:
        raise Exit(1, *(lines + [check_status("checks", count)]))
    if after_checks:
        raise Exit(1, *(lines + [check_status("integrity", count)]))
    raise Exit(0, *(lines + ["GATE pass mode=check base=%s tree=%s allowed=%d checks=%d" % (
        sha, tree[:12], sum(1 for f in findings if f["allowed"]), len(checks))]))


# --- verdict ------------------------------------------------------------

SHAPE = ("the reviewer's reply, with a `Tree: <sha256>` line, piped through test-first-code-review's "
         "scripts/report.sh, whose report block (`== test-first-code-review report v1 ==` and its lines) ends it")
# The report block test-first-code-review's report.sh prints after the reply:
# that skill owns the format, and this is the one place review-loop reads it.
BLOCK_RE = re.compile(r"== test-first-code-review report (\S+) ==")
BLOCK_REFUSED = "== test-first-code-review report refused =="
BLOCK_VERSION = "v1"
BLOCK_LINE = re.compile(r"(VERDICT|CLAIM (?:met|not met|not covered|untestable)|MISSING|RUN|HARNESS): (.*)")
FINDING_LINE = re.compile(r"FINDING (error|fix|misleading|incorrect|pre-existing)(?: (.+?))?: (.*)")
HARNESSES = ("claude-code", "codex", "unknown")
TREE_RE = re.compile(r"\s*Tree:\s*`?([0-9a-f]{64})`?\s*")


def read_block(lines):
    """(block, None) for the v1 report block that ends lines, else (None,
    what's wrong). block: verdict, outcome, claims, findings, missing, run,
    harness, and lines, the block's lines as printed."""
    if any(l.rstrip("\r") == BLOCK_REFUSED for l in lines):
        why = next((l.rstrip("\r") for l in lines if l.startswith("REFUSED:")), "REFUSED: (no reason given)")
        return None, "test-first-code-review's report.sh refused the reply: %s" % one_line(why, 300)
    at = max((i for i, l in enumerate(lines) if BLOCK_RE.fullmatch(l.rstrip("\r"))), default=None)
    if at is None:
        return None, "no test-first-code-review report block: the reply wasn't piped through its scripts/report.sh"
    version = BLOCK_RE.fullmatch(lines[at].rstrip("\r")).group(1)
    if version != BLOCK_VERSION:
        return None, "a test-first-code-review report block of version %s, which these scripts don't know" % one_line(version, 40)
    b = {"claims": [], "findings": [], "lines": [lines[at].rstrip("\r")]}
    body = [l.rstrip("\r") for l in lines[at + 1:]]
    while body and not body[-1].strip():
        body.pop()
    for l in body:
        f = FINDING_LINE.fullmatch(l)
        m = BLOCK_LINE.fullmatch(l)
        if not f and not m:
            return None, "a line in the report block that isn't one of its own: %s" % one_line(l, 120)
        b["lines"].append(l)
        if f:
            b["findings"].append({"label": f.group(1), "where": f.group(2), "text": f.group(3)})
            continue
        key, value = m.group(1), m.group(2)
        if key.startswith("CLAIM "):
            b["claims"].append({"status": key[6:], "claim": value})
        elif key.lower() in b:
            return None, "two %s lines in the report block" % key
        else:
            b[key.lower()] = value
    verdict = b.get("verdict")
    outcome = dict(VERDICTS).get(verdict)
    if outcome is None:
        return None, "the report block's VERDICT line isn't one of the four verdicts: %s" % one_line(told(verdict), 120)
    if b.get("harness") not in HARNESSES:
        return None, "the report block has no HARNESS line of %s" % ", ".join(HARNESSES)
    b.update({"verdict": verdict, "outcome": outcome})
    return b, None


def read_report(text):
    """((verdict, outcome, tree, block), None) for a report in the shape the
    prompt asks for: a reply with a Tree: line, then test-first-code-review's
    report block, which gives the verdict. Else (None, what's wrong)."""
    lines = text.split("\n")
    block, problem = read_block(lines)
    if block is None:
        return None, problem
    at = max(i for i, l in enumerate(lines) if BLOCK_RE.fullmatch(l.rstrip("\r")))
    tree = next((m.group(1) for m in (TREE_RE.fullmatch(l) for l in lines[:at]) if m), None)
    if not tree:
        return None, "no `Tree: <sha256>` line in the reply, with the 64 hex digits fingerprint.sh printed"
    return (block["verdict"], block["outcome"], tree, block), None


def read_legacy_report(text):
    """(verdict, outcome, tree) for a report from before the report block: a
    `## Verdict` line, the verdict on the next non-empty line, and a Tree:
    line after it. Only for reading a run recorded before: report.sh no
    longer writes one."""
    lines = text.split("\n")
    at = next((i for i, l in enumerate(lines) if l.rstrip("\r \t") == "## Verdict"), None)
    at = next((i for i in range(at + 1, len(lines)) if lines[i].strip()), None) if at is not None else None
    if at is None:
        return None
    said = re.sub(r"[*_]", "", lines[at]).strip()
    found = next(((v, o) for v, o in VERDICTS if said.startswith(v) and VERDICT_END.match(said[len(v):])), None)
    tree = next((m.group(1) for m in (TREE_RE.fullmatch(l) for l in lines[at + 1:]) if m), None)
    return (found[0], found[1], tree) if found and tree else None


def parse_report(text):
    """(verdict, outcome, tree, block or None), or None if the report is in
    neither shape: a report block's, or, in a run recorded before it, the old
    one."""
    parsed, _ = read_report(text)
    if parsed:
        return parsed
    if any(BLOCK_RE.fullmatch(l.rstrip("\r")) or l.rstrip("\r") == BLOCK_REFUSED for l in text.split("\n")):
        return None
    legacy = read_legacy_report(text)
    return legacy + (None,) if legacy else None


def round_records(n, gate):
    """The files of a reviewed round the ledger records: its gate.json,
    prompt.md and report.md, and the log of each check its gate ran. A
    gate.json from before checks existed has none."""
    checks = gate.get("checks") if isinstance(gate.get("checks"), list) else []
    return (["round-%d/%s" % (n, x) for x in ("gate.json", "prompt.md", "report.md")]
            + ["round-%d/checks/%s.log" % (n, r["name"]) for r in checks
               if isinstance(r, dict) and r.get("outcome") != "absent" and isinstance(r.get("name"), str)])


def cmd_verdict(argv):
    if argv:
        raise Exit(2, "usage: verdict.sh", "REVIEW-LOOP ERROR reason=usage")
    need_git("REVIEW-LOOP ERROR reason=no-git")
    top = toplevel()
    if not top:
        raise Exit(1, "REVIEW-LOOP ERROR reason=no-run-dir (not in a git repo)")
    run = checked_run(top)
    st, lk = run.state, run.lock
    if st.get("terminal"):
        line = terminal_line(run, top)
        raise Exit(0 if line.startswith("REVIEW-LOOP PASS ") else 1, line)
    if not st["open"]:
        if st.get("last"):
            raise Exit(1, st["last"])
        raise Exit(1, run.line("REVIEW-LOOP ERROR reason=no-open-round"))
    n = st["round"]
    gate = try_json(run.round_file(n, "gate.json"))
    if not isinstance(gate, dict) or "tree" not in gate:
        raise Exit(1, "verdict.sh: %s is gone; run gate.sh again" % run.round_file(n, "gate.json"),
                   run.line("REVIEW-LOOP ERROR reason=no-open-round"))
    path = run.round_file(n, "report.md")
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        raise Exit(1, "verdict.sh: no report at %s" % path, run.line("REVIEW-LOOP ERROR reason=no-report"))
    parsed, problem = read_report(b2s(data))
    if parsed is None:
        raise Exit(1, "verdict.sh: %s has %s; it needs %s" % (path, problem, SHAPE),
                   run.line("REVIEW-LOOP ERROR reason=bad-report"))
    # Only report.sh writes a report, and it records the hash of what it
    # wrote: a report.md it never wrote, or one changed since, isn't read.
    wrote = st.get("report") if isinstance(st.get("report"), dict) else {}
    if wrote.get("round") != n or not isinstance(wrote.get("sha256"), str):
        raise Exit(1, "verdict.sh: report.sh didn't write %s; the reviewer writes its report with report.sh only" % path,
                   run.line("REVIEW-LOOP ERROR reason=no-report"))
    if sha256_bytes(data) != wrote["sha256"]:
        raise Exit(1, "verdict.sh: %s changed since report.sh wrote it; a report is replaced through report.sh only" % path,
                   run.line("REVIEW-LOOP ERROR reason=report-changed"))
    verdict, outcome, tree, block = parsed
    now_fp = fingerprint(top)
    record = {"verdict": verdict, "tree": gate["tree"], "report_tree": tree, "tree_after": now_fp,
              "report_sha256": wrote["sha256"], "mode": gate.get("mode"), "harness": gate.get("harness"),
              "reviewer_harness": block["harness"], "scripts": dir_scripts_id(HERE), "called": CALLED}
    if tree != gate["tree"] or now_fp != gate["tree"]:
        outcome = "STOPPED"
        line = run.line("REVIEW-LOOP STOPPED round=%d reason=tree-changed" % n)
    elif outcome == "PASS":
        allowed = sum(1 for f in gate.get("findings", []) if f.get("allowed"))
        line = run.line("REVIEW-LOOP PASS round=%d tree=%s lock=%s allowed=%d source=%s%s"
                        % (n, gate["tree"][:12], lk["lock"][:12], allowed, lk["source"], api_note(lk)))
    elif outcome == "BLOCKED":
        line = run.line("REVIEW-LOOP BLOCKED round=%d reason=cannot-determine" % n)
    else:
        line = run.line('REVIEW-LOOP CONTINUE round=%d verdict="%s"' % (n, verdict))
    try:
        run.append_ledger(round_records(n, gate))
        record.update({"outcome": outcome, "line": line})
        st["rounds"][str(n)] = record
        st.update({"open": False, "last": line, "terminal": line if outcome in TERMINAL else None})
        run.save()
    except OSError:
        raise Exit(1, run.line("REVIEW-LOOP ERROR reason=no-run-dir root=%s" % os.path.dirname(os.path.dirname(run.path))))
    raise Exit(0 if outcome == "PASS" else 1, line)


# --- report -------------------------------------------------------------

def cmd_report(argv):
    """The reviewer's one way to write its report: read it from stdin, check
    its shape as verdict.sh does, and write it, byte for byte, to the open
    round's report.md, recording its sha256 in state.json for verdict.sh.
    Replaces an earlier report of the round until verdict.sh records the
    round. Never compares the Tree: line with the gate's: that's verdict.sh's."""
    if argv:
        raise Exit(2, "usage: report.sh < <report file>", "REPORT refused reason=usage")
    if sys.stdin is None or sys.stdin.isatty():
        raise Exit(2, "report.sh: pipe the report in on stdin, as the round's prompt shows",
                   "REPORT refused reason=usage")
    data = sys.stdin.buffer.read()
    need_git("REVIEW-LOOP ERROR reason=no-git")
    top = toplevel()
    if not top:
        raise Exit(1, "REVIEW-LOOP ERROR reason=no-run-dir (not in a git repo)")
    run = checked_run(top)
    st = run.state
    if st.get("terminal") or not st.get("open") or not os.path.isfile(run.round_file(st["round"], "prompt.md")):
        why = ("the run has ended" if st.get("terminal") else
               "round %d is recorded already, and no round after it is open" % st["round"] if st.get("last") else
               "no round is open: gate.sh hasn't opened one")
        raise Exit(1, "report.sh: %s; wrote nothing" % why, run.line("REPORT refused reason=no-open-round"))
    n = st["round"]
    path = run.round_file(n, "report.md")
    parsed, problem = read_report(b2s(data))
    if parsed is None:
        raise Exit(1, "report.sh: wrote nothing: the report has %s; it needs %s" % (problem, SHAPE),
                   run.line("REPORT refused reason=bad-report round=%d" % n))
    try:
        write_bytes(path, data)
        st["report"] = {"round": n, "sha256": sha256_bytes(data), "time": now()}
        run.save()
    except OSError:
        raise Exit(1, run.line("REVIEW-LOOP ERROR reason=no-run-dir root=%s" % os.path.dirname(os.path.dirname(run.path))))
    raise Exit(0, run.line('REPORT written round=%d verdict="%s" sha256=%s report=%s'
                           % (n, parsed[0], st["report"]["sha256"][:12], path)))


# --- verify -------------------------------------------------------------

def verify_run(run, top):
    """Raise Exit with what verify.sh prints for run, and its status."""
    if run.state is None:
        raise Exit(1, run.line("REVIEW-LOOP TAMPERED %s" % run.file("state.json")))
    entries = run.ledger()
    if entries is None:
        raise Exit(1, run.line("REVIEW-LOOP TAMPERED %s" % run.file("ledger.sha256")))
    for want, name in entries:
        try:
            ok = sha256_file(run.file(name)) == want
        except OSError:
            ok = False
        if not ok:
            raise Exit(1, run.line("REVIEW-LOOP TAMPERED %s" % run.file(name)))
    problem = lock_problem(run)
    if problem:
        raise Exit(1, run.line("REVIEW-LOOP TAMPERED %s" % problem))
    st = run.state
    term = st.get("terminal") or ""
    if not term.startswith("REVIEW-LOOP PASS "):
        state = ("blocked" if term.startswith("REVIEW-LOOP BLOCKED") else "stopped" if term
                 else "open" if st.get("open") else "continue" if st.get("last") else "locked")
        raise Exit(1, *([term] if term else []) + [run.line("REVIEW-LOOP NO-PASS state=%s" % state)])
    n = st["round"]
    names = set(name for _, name in entries)
    try:
        gate = read_json(run.round_file(n, "gate.json"))
        if not isinstance(gate, dict) or not all(x in names for x in round_records(n, gate)):
            raise ValueError
        with open(run.round_file(n, "report.md"), "rb") as f:
            parsed = parse_report(b2s(f.read()))
        if not parsed or parsed[1] != "PASS" or parsed[2] != gate["tree"] or gate["lock"] != run.lock["lock"]:
            raise ValueError
    except (OSError, ValueError, KeyError):
        raise Exit(1, run.line("REVIEW-LOOP TAMPERED %s" % run.file("state.json")))
    if fingerprint(top) != gate["tree"]:
        raise Exit(1, run.line("REVIEW-LOOP STALE round=%d" % n))
    allowed = sum(1 for f in gate.get("findings", []) if isinstance(f, dict) and f.get("allowed"))
    raise Exit(0, run.line("REVIEW-LOOP VERIFIED round=%d tree=%s lock=%s allowed=%d source=%s%s"
                           % (n, gate["tree"][:12], run.lock["lock"][:12], allowed, run.lock.get("source"),
                              api_note(run.lock))))


# --- verify --report ------------------------------------------------------

# The report's headings, in the order it prints them, each as "== <name> ==".
# They're an interface: tests and the reply's graders match them, so they're
# set here and nowhere else.
REPORT_SECTIONS = ("Outcome", "Requirement", "Base and tree", "Scripts", "Rounds", "Last review", "Reviewer", "Relaxed",
                   "Flagged for the reviewer", "Checks", "Not shown by this record", "Changed files", "Re-check",
                   "Suggested /goal")
# What the report prints for a fact the run's files don't hold, as a run
# from before the report, or before the change that records it, doesn't.
NOT_RECORDED = "not recorded"
REPORT_WIDTH = 100
SOURCES = {"script": "script: lock.sh fetched it itself",
           "base": "base: a file committed at the base, which lock.sh read with git",
           "agent": "agent: a text file the implementer supplied"}


def heading(name):
    return "== %s ==" % name


def prose(text, indent=""):
    """text wrapped to the report's width, for sentences; a path or a command
    is never wrapped, so it can be copied whole. A "- " item's later lines
    line up under its text."""
    rest = indent + "  " if text.startswith("- ") else indent
    return textwrap.wrap(text, REPORT_WIDTH, initial_indent=indent, subsequent_indent=rest,
                         break_long_words=False, break_on_hyphens=False) or [indent]


def pack(chunks, indent="", rest=None):
    """chunks joined by spaces into lines no wider than the report's width,
    each chunk kept whole: a path or a finding, which may hold a space, is
    one chunk, and a sentence a chunk a word (words()). A chunk wider than
    the width on its own gets a line to itself. Lines after the first take
    rest's indent, two spaces more than indent's unless given."""
    rest = indent + "  " if rest is None else rest
    lines, line = [], indent
    for c in chunks:
        if line.strip() and len(line) + 1 + len(c) > REPORT_WIDTH:
            lines.append(line)
            line = rest + c
        else:
            line += (" " if line.strip() else "") + c
    return lines + [line]


def words(text):
    return text.split(" ")


def listed(items, end):
    """items as chunks of a list, each kept whole: a comma after each but
    the last, end after the last."""
    return [x + ("," if i < len(items) - 1 else end) for i, x in enumerate(items)]


def printed(line, indent="  "):
    """A line the gate printed, in its own terms, within the report's width:
    `gate.sh: … <path>`, or `<kind> <rest>`, the path or the rest whole."""
    m = re.match(r"(gate\.sh: [^/]*?) (/.*)\Z", line)
    if m:
        return pack(words(m.group(1)) + [m.group(2)], indent)
    kind, _, rest = line.partition(" ")
    return pack([kind] + ([rest] if rest else []), indent)


def told(value):
    """A recorded value as text, or NOT_RECORDED."""
    return NOT_RECORDED if value is None or value == "" else str(value)


def short(tree):
    return tree[:12] if isinstance(tree, str) else NOT_RECORDED


def as_dict(value):
    return value if isinstance(value, dict) else {}


def as_list(value):
    return value if isinstance(value, list) else []


class Record:
    """What a run's files hold, read once, for the report. Nothing here
    writes, and a fact a file doesn't hold reads as None, not an error."""

    def __init__(self, run, top, verified):
        self.run, self.top, self.verified = run, top, verified
        self.lock = run.lock
        self.req = as_dict(self.lock.get("requirement"))
        self.state = run.state_raw if run.state_raw is not None else {}
        rounds = as_dict(self.state.get("rounds"))
        self.verdicts = dict((int(k), v) for k, v in rounds.items()
                             if isinstance(k, str) and k.isdigit() and isinstance(v, dict))
        self.gates, self.prompted, self.reported = {}, set(), set()
        try:
            names = os.listdir(run.path)
        except OSError:
            names = []
        for name in names:
            m = re.fullmatch(r"round-([0-9]+)", name)
            if not m:
                continue
            n = int(m.group(1))
            gate = try_json(run.round_file(n, "gate.json"))
            if isinstance(gate, dict):
                self.gates[n] = gate
            if os.path.isfile(run.round_file(n, "prompt.md")):
                self.prompted.add(n)
            if os.path.isfile(run.round_file(n, "report.md")):
                self.reported.add(n)
        # None for a run from before failed gates were kept.
        fails = self.state.get("gate_fails")
        self.fails = [f for f in fails if isinstance(f, dict)] if isinstance(fails, list) else None
        self.term = self.state.get("terminal") if isinstance(self.state.get("terminal"), str) else ""
        m = re.search(r" reason=(\S+)", self.term)
        self.reason = m.group(1) if m else None
        self.round = self.state.get("round") if isinstance(self.state.get("round"), int) else None
        self.base = self.lock.get("base") if isinstance(self.lock.get("base"), str) else None
        try:
            self.fp = fingerprint(top)
        except Exit:
            self.fp = "unknown: fingerprint.sh failed"

    def last_gate(self):
        """(n, gate.json) of the last round with one, or (None, {})."""
        return (max(self.gates), self.gates[max(self.gates)]) if self.gates else (None, {})

    def later_fail(self):
        """The failed gate after the last round the run recorded, if the run
        hasn't ended and that's where it stands."""
        if self.term or self.state.get("open") or not self.fails:
            return None
        f = self.fails[-1]
        return f if isinstance(f.get("round"), int) and f["round"] > (self.round or 0) else None

    def events(self):
        """Each gate the record holds, in order: [(n, kind, entry)], kind
        "fail" for a failed gate kept in state.json, "gate" for a round's
        gate.json. A gate.json a failed gate wrote, the run keeps as a failed
        gate too, so it's shown once."""
        out, kept = [], set()
        for f in self.fails or []:
            if isinstance(f.get("round"), int):
                out.append((f["round"], "fail", f))
                kept.add((f["round"], f.get("time")))
        for n, g in self.gates.items():
            if n not in self.prompted and (n, g.get("time")) in kept:
                continue
            out.append((n, "gate", g))
        # Within a round, its failed gates came first: the gate that opened
        # it replaced any gate.json before it.
        return sorted(out, key=lambda e: (e[0], e[1] == "gate"))


def last_status(r):
    """The last status line a script printed for the run, as far as its
    files show."""
    if r.term:
        return r.term
    f = r.later_fail()
    if f:
        return "GATE fail reason=%s findings=%s" % (told(f.get("reason")), told(f.get("findings")))
    if r.state.get("open") and isinstance(r.state.get("gate_line"), str):
        return r.state["gate_line"]
    if isinstance(r.state.get("last"), str):
        return r.state["last"]
    return "none yet: the run is locked, and no round was gated"


def report_verdict(r, n):
    """The verdict line of round n's report.md, as the reviewer wrote it."""
    try:
        with open(r.run.round_file(n, "report.md"), "rb") as f:
            lines = b2s(f.read()).split("\n")
    except OSError:
        return None
    at = next((i for i, l in enumerate(lines) if l.rstrip("\r \t") == "## Verdict"), None)
    at = next((i for i in range(at + 1, len(lines)) if lines[i].strip()), None) if at is not None else None
    return lines[at].strip() if at is not None else None


def gate_lines(g):
    """What a gate.json shows stopped its gate, in the gate's own terms, for
    a run from before failed gates were kept: its red checks and the
    findings no allow line covered."""
    out = []
    for c in as_list(g.get("checks")):
        c = as_dict(c)
        if c.get("outcome") == "timeout":
            out.append("check %s timeout" % c.get("name"))
        elif c.get("outcome") in ("fail", "unavailable"):
            out.append("check %s %sexit %s" % (c.get("name"), "unavailable " if c["outcome"] == "unavailable" else "",
                                               told(c.get("exit"))))
    out += ["%s %s" % (f.get("kind"), f.get("path")) for f in as_list(g.get("findings"))
            if isinstance(f, dict) and not f.get("allowed")]
    return out


def outcome_section(r):
    said = r.verified.split(" ")
    word = said[1] if said[0] == "REVIEW-LOOP" and len(said) > 1 else r.verified
    out = ["Last status line:", "  " + last_status(r), "verify.sh now: %s, as the last line says" % word]
    st, n = r.state, r.round
    if r.run.state_raw is None:
        return out + ["state.json is unreadable, so where the run stands isn't known."]
    if r.run.state is None:
        out += prose("state.json isn't in the shape the scripts read (bad or missing: %s), so what follows is "
                     "only what its well-formed fields show." % ", ".join(r.run.state_bad))
    if r.term.startswith("REVIEW-LOOP PASS "):
        return out + ["Passed at round %s." % told(n)]
    if not r.term:
        later = r.later_fail()
        if st.get("open"):
            return out + ["Unfinished: round %s is open. It was gated, and no verdict is recorded." % told(n)]
        if later:
            return out + ["Unfinished: the last gate, for round %s, failed, on:" % later["round"]] + [
                x for l in as_list(later.get("lines")) for x in printed(told(l))]
        if st.get("last"):
            return out + ["Unfinished: round %s ended in CONTINUE, and no round was gated after it." % told(n)]
        return out + ["Unfinished: no round was gated."]
    if r.reason in ("integrity", "checks", "checks-unavailable"):
        f = r.fails[-1] if r.fails else None
        if f and f.get("reason") == r.reason:
            how = ("Blocked at the gate for round %s: a check couldn't run. It printed:" if r.reason == "checks-unavailable"
                   else "Stopped at the gate for round %s, its third failure in a row. It printed:")
            return out + [how % told(f.get("round"))] + [x for l in as_list(f.get("lines")) for x in printed(told(l))]
        gn, g = r.last_gate()
        shown = gate_lines(g) if gn is not None and gn not in r.prompted else []
        if shown:
            return out + ["Stopped at the gate for round %s, on:" % gn] + [x for l in shown for x in printed(l)]
        return out + ["Stopped at the gate, reason=%s; the findings that stopped it: %s" % (r.reason, NOT_RECORDED)]
    if r.reason == "max-rounds":
        return out + ["Stopped by the round limit: max_rounds=%s." % told(r.lock.get("max_rounds"))]
    v = r.verdicts.get(n, {})
    if r.reason == "no-change":
        return out + prose("Stopped: the tree is the one round %s reviewed, and that round didn't pass: %s."
                           % (told(n), told(v.get("verdict"))))
    if r.reason == "tree-changed":
        return out + prose("Stopped at round %s: the tree changed while the reviewer had it, or its report names "
                           "another tree." % told(n)) + [
            "  tree the gate gave the reviewer: %s" % told(v.get("tree")),
            "  Tree: in the report:             %s" % told(v.get("report_tree")),
            "  tree once the report was in:     %s" % told(v.get("tree_after"))]
    if r.reason == "cannot-determine":
        return out + ["Blocked at round %s: the reviewer's verdict was Cannot determine:" % told(n)] + prose(
            told(report_verdict(r, n) if n is not None else None), "  ")
    return out + ["Ended: reason=%s" % told(r.reason)]


def requirement_section(r):
    lk, req = r.lock, r.req
    src = lk.get("source")
    out = ["Source: %s" % SOURCES.get(src, told(src))]
    kind = req.get("kind")
    if kind == "base":
        out += pack(["From:", told(req.get("path"))] + words("at the base %s, blob %s" % (told(r.base), told(req.get("blob")))))
    elif kind == "text":
        out += ["From: a text file:", "  " + told(req.get("from"))]
    else:
        out += pack(["From:", told(req.get("from"))] + words("(%s)" % told(req.get("label"))))
        fetch = lk.get("fetch")
        if isinstance(fetch, dict):
            out += pack(["Fetched:", "via", told(fetch.get("via")) + ",", "from", told(fetch.get("api"))])
        elif kind in ("issue", "pr"):
            out.append("Fetched: %s" % NOT_RECORDED)
    out.append("SHA-256: %s" % told(req.get("sha256")))
    try:
        with open(r.run.file("requirement.md"), "rb") as f:
            text = b2s(f.read())
        first = next((l.strip() for l in text.split("\n") if l.strip()), None)
    except OSError:
        first = None
    out += pack(["First", "line:"] + words(told(first)))
    if src == "base":
        path = req.get("path")
        log = "git log -1 %s -- %s" % (told(r.base), shlex.quote(path) if isinstance(path, str) else NOT_RECORDED)
        c = req.get("commit")
        if "commit" not in req:
            out.append("Last changed in: %s" % NOT_RECORDED)
        elif isinstance(c, dict):
            out += pack(words("Last changed in: commit %s by %s <%s> on %s: %s" % tuple(
                told(c.get(k)) for k in ("sha", "author", "email", "date", "subject"))))
        elif req.get("history_ends"):
            out += prose("Last changed in: git can't name the commit that last changed it: this clone is shallow, "
                         "and its history ends at commit %s, where every file looks added. In a full clone, this "
                         "names it:" % req["history_ends"]) + ["  " + log]
        else:
            out += prose("Last changed in: git can't name the commit that last changed it. In a full clone, this "
                         "names it:") + ["  " + log]
    allow = lk.get("allow")
    if isinstance(allow, list):
        out += [l for a in allow for l in pack(["review-loop-allow:", told(a)])] or ["review-loop-allow: none"]
    else:
        out.append("review-loop-allow: %s" % NOT_RECORDED)
    return out


def base_and_tree_section(r):
    out = []
    said = git(["-c", "log.showSignature=false", "log", "-1", "--no-color", "--format=%aI %an %s", r.base],
               r.top, check=False) if r.base and not r.base.startswith("-") else None
    out += pack(["Base:", told(r.base)] + (words(b2s(said).strip()) if said else []))
    reviewed = max(r.verdicts) if r.verdicts else None
    tree = r.verdicts[reviewed].get("tree") if reviewed is not None else None
    if reviewed is None:
        out.append("Reviewed tree: none yet: no round has a verdict")
    else:
        out.append("Reviewed tree: %s, round %d's" % (told(tree), reviewed))
    if r.state.get("open") and isinstance(r.round, int):
        out.append("Gated tree: %s, open round %d's" % (told(as_dict(r.gates.get(r.round)).get("tree")), r.round))
    same = "" if tree is None else ", the reviewed tree" if tree == r.fp else ", not the reviewed tree"
    out.append("Tree now: %s%s" % (r.fp, same))
    head = git(["rev-parse", "--verify", "--quiet", "HEAD"], r.top, check=False)
    out.append("HEAD now: %s" % (b2s(head).strip() if head else "none"))
    return out


def scripts_section(r):
    sc = as_dict(r.lock.get("scripts"))
    out = ["Locked: %s, copied to:" % sc["id"], "  " + r.run.file("scripts")] if sc.get("id") else [
        "Locked: %s" % NOT_RECORDED]
    out += ["This report: %s, from:" % told(dir_scripts_id(HERE)), "  " + HERE]
    for n, kind, e in r.events():
        what = "gate" if kind == "gate" and n in r.prompted else "gate (failed)"
        out.append("round %d %s: called %s, ran %s" % (n, what, told(e.get("called")), told(e.get("scripts"))))
        v = r.verdicts.get(n)
        if kind == "gate" and v:
            out.append("round %d verdict: called %s, ran %s" % (n, told(v.get("called")), told(v.get("scripts"))))
    if r.fails is None:
        out.append("failed gates: %s" % NOT_RECORDED)
    return out


def rounds_section(r):
    """A line a gate, in order: each failed gate, then the gate that opened
    the round, with its findings, the round's verdict, and the tree. A run
    from before failed gates were kept says they aren't recorded."""
    out = []
    for n, kind, e in r.events():
        tree = ["tree", short(e.get("tree"))]
        if kind == "fail":
            said = [l for l in as_list(e.get("lines")) if isinstance(l, str) and not l.startswith("gate.sh:")]
            out += pack(words("round %d: gate fail (%s)%s" % (n, told(e.get("reason")), ":" if said else ";"))
                        + listed(said, ";") + tree)
            continue
        findings = [f for f in as_list(e.get("findings")) if isinstance(f, dict)]
        allowed = ["allowed %s %s" % (f.get("kind"), f.get("path")) for f in findings if f.get("allowed")]
        if n not in r.prompted:
            # A gate.json the run kept no failed gate for: one from before
            # they were kept, or a gate whose checks left the tree the last
            # round reviewed, which stopped the run.
            said = gate_lines(e) + allowed
            out += pack(words("round %d: %s%s" % (n, "gate fail" if gate_lines(e) else "gate opened no round",
                                                  ":" if said else ";")) + listed(said, ";") + tree)
            continue
        v = r.verdicts.get(n)
        if v:
            verdict = "verdict %s, %s" % (told(v.get("verdict")), told(v.get("outcome")))
            if v.get("outcome") == "STOPPED":
                verdict += " (reason=tree-changed)"
        elif r.state.get("open") and n == r.round:
            verdict = "no verdict yet: the round is open"
        else:
            verdict = "no verdict: the round closed unreviewed"
        out += pack(words("round %d: gate pass (allowed %d)%s" % (n, len(allowed), ":" if allowed else ";"))
                    + listed(allowed, ";") + words(verdict + ";") + tree)
    if r.fails is None:
        out.append("failed gates: %s" % NOT_RECORDED)
    return out


def last_reviewed(r):
    """(n, its verdict record, its report block or None, whether report.md
    read) for the last round with a verdict, or (None, {}, None, False)."""
    if not r.verdicts:
        return None, {}, None, False
    n = max(r.verdicts)
    try:
        with open(r.run.round_file(n, "report.md"), "rb") as f:
            parsed = parse_report(b2s(f.read()))
    except OSError:
        parsed = None
    return n, r.verdicts[n], parsed[3] if parsed else None, parsed is not None


def last_review_section(r):
    """The last reviewed round's report block, as test-first-code-review's
    report.sh printed it: its VERDICT, every FINDING, pre-existing ones
    included, and MISSING and RUN."""
    n, v, block, read = last_reviewed(r)
    if n is None:
        return ["none yet: no round has a verdict"]
    out = ["From round %d's report:" % n]
    if block is None:
        out.append("VERDICT: %s" % told(v.get("verdict")))
        why = "a report from before the report block" if read else "round %d's report.md doesn't read" % n
        return out + pack(words("FINDING, MISSING and RUN lines: %s: %s" % (NOT_RECORDED, why)))
    for line in block["lines"]:
        if line.startswith(("VERDICT: ", "FINDING ", "MISSING: ", "RUN: ")):
            out += pack(words(line))
        if line.startswith("VERDICT: ") and not block["findings"]:
            out.append("FINDING lines: none")
    return out


VENDORS = {"claude-code": "Claude", "codex": "Codex"}


def reviewer_section(r):
    """Same vendor or cross vendor, from the reviewer's harness, as
    test-first-code-review's report.sh read it, and the implementer's, as
    gate.sh read it, in the last reviewed round."""
    n, v, block, _ = last_reviewed(r)
    if n is None:
        return ["none yet: no round has a verdict"]
    g = as_dict(r.gates.get(n))
    mode = v.get("mode") or g.get("mode")
    mine = v.get("harness") or g.get("harness")
    theirs = v.get("reviewer_harness") or (block or {}).get("harness")
    if VENDORS.get(mine) and VENDORS.get(theirs):
        said = ("same-vendor, not cross-vendor" if VENDORS[mine] == VENDORS[theirs] else "cross-vendor") + (
            ": a %s reviewer for a %s implementer" % (VENDORS[theirs], VENDORS[mine]))
    elif mine is None or theirs is None:
        said = "%s: the run's record doesn't hold both harnesses" % NOT_RECORDED
    else:
        said = "vendor not known: a harness is unknown"
    return ["Reviewer: %s" % said, "Mode: %s, round %d" % (told(mode), n),
            "Reviewer's harness: %s, as test-first-code-review's report.sh read it" % told(theirs),
            "Implementer's harness: %s, as gate.sh read it" % told(mine)]


def goal_section(r):
    """The /goal line SKILL.md suggests, filled in from the lock, for a
    conversation that set none."""
    kind = r.req.get("kind")
    if kind in ("issue", "pr"):
        what = r.req.get("from")
    elif kind == "base":
        what = r.req.get("path")
    else:
        try:
            with open(r.run.file("requirement.md"), "rb") as f:
                what = next((l.strip() for l in b2s(f.read()).split("\n") if l.strip()), None)
        except OSError:
            what = None
    if not isinstance(what, str) or not what:
        return ["/goal: %s: the lock names no requirement" % NOT_RECORDED]
    return prose("For the user's next task, when no /goal was set for this one, filled in from the lock:") + [
        "/goal Use review-loop for %s. Done when the last review-loop status" % what.rstrip(". "),
        "line in this conversation, printed after the last edit to the working tree,",
        "starts with REVIEW-LOOP PASS, REVIEW-LOOP VERIFIED, REVIEW-LOOP BLOCKED,",
        "REVIEW-LOOP STOPPED, or REVIEW-LOOP NO-PASS state=blocked or state=stopped."]


def allow_origin(r):
    """Where the lock's allow lines came from, as chunks for pack()."""
    src, req = r.lock.get("source"), r.req
    if src == "script":
        return ["from"] + words(told(req.get("label"))) + words("as lock.sh fetched it")
    if src == "base":
        return ["from", told(req.get("path"))] + words("as committed at the base")
    return words("from a file the implementer supplied:") + [told(req.get("from"))]


def is_exclude_pathspec(spec):
    """True for a pathspec git reads as an exclude: the short magic `:!`
    or `:^`, alone or beside `/` (`:/!x`), or the long form with an
    `exclude` word, `:(exclude)x` or `:(exclude,glob)x`."""
    if not spec.startswith(":"):
        return False
    if spec.startswith(":("):
        end = spec.find(")")
        return end > 0 and "exclude" in [w.strip() for w in spec[2:end].split(",")]
    for ch in spec[1:]:
        if ch in "!^":
            return True
        if ch != "/":
            return False
    return False


def relaxed_section(r):
    out = []
    specs = [a for a in as_list(r.lock.get("allow")) if isinstance(a, str)]
    allowed = []
    for n, g in sorted(r.gates.items()):
        for f in as_list(g.get("findings")):
            if isinstance(f, dict) and f.get("allowed"):
                key = (told(f.get("kind")), told(f.get("path")))
                hit = next((a for a in allowed if a[0] == key), None)
                if hit:
                    hit[1].append(n)
                else:
                    allowed.append((key, [n]))
    if allowed:
        # Which line covered each path, as the gate matched them: by git,
        # each include pathspec at the base and among the untracked files.
        # An exclude line only narrows what the includes cover, so it
        # covers nothing on its own; with no include line at all, git reads
        # the excludes as everything but them, and that is what covered it.
        includes = [s for s in specs if not is_exclude_pathspec(s)]
        excludes = [s for s in specs if is_exclude_pathspec(s)]
        covers = dict((spec, allowed_paths(r.top, r.base, [spec])) for spec in includes) if r.base else {}
        for (kind, path), ns in allowed:
            by = [s for s in includes if path in covers.get(s, ())]
            out += pack(["allowed", kind, path + ","] + words("round%s %s" % ("s" if len(ns) > 1 else "",
                                                                               ", ".join(map(str, ns)))))
            origin = allow_origin(r)
            for s in by:
                out += pack(["on", "review-loop-allow:", s + ","] + origin, "  ")
            if not by and excludes and not includes:
                out += pack(words("because every review-loop-allow line is an exclude, which git reads as every "
                                  "path but those they name, and") + [path] + words("is outside them:"), "  ")
                for s in excludes:
                    out += pack(["excluding", "review-loop-allow:", s + ","] + origin, "    ")
            elif not by:
                out += pack(words("on one of the lock's review-loop-allow lines,") + origin[:-1] + [origin[-1] + ";"]
                            + words("none matches") + [path] + words("in the tree now"), "  ")
    limit = r.lock.get("max_rounds")
    if limit != DEFAULT_MAX_ROUNDS:
        out.append("round limit %s, not the default %d" % (told(limit), DEFAULT_MAX_ROUNDS))
    if r.lock.get("supersedes"):
        out += ["superseded: this run took over from one that never reached a terminal line:",
                "  %s" % r.lock["supersedes"]]
    if api_note(r.lock):
        f = r.lock["fetch"]
        out += ["API: the requirement was fetched from %s," % f["api"],
                "  not the host's usual API, %s" % told(f.get("default_api"))]
    for n, kind, e in r.events():
        what = "gate" if kind == "gate" and n in r.prompted else "gate (failed)"
        records = [(what, e)] + ([("verdict", r.verdicts[n])] if kind == "gate" and n in r.verdicts else [])
        for name, rec in records:
            if rec.get("called") and rec.get("scripts") and rec["called"] != rec["scripts"]:
                out.append("round %d %s: called from scripts %s, ran the locked copy %s"
                           % (n, name, rec["called"], rec["scripts"]))
    return out


def flagged_section(r):
    n, g = r.last_gate()
    if n is None:
        return []
    out = []
    if "gone_tests" in g:
        out += [l for t in as_list(g["gone_tests"]) if isinstance(t, dict)
                for l in pack(["gone-test", "%s," % t.get("name"), "in", "%s" % t.get("path")])]
    else:
        out.append("gone tests: %s" % NOT_RECORDED)
    if r.lock.get("checks"):
        for key, word in (("written_by_checks", "written-by-checks"), ("removed_by_checks", "removed-by-checks")):
            if key in g:
                out += [l for p in as_list(g[key]) for l in pack([word, "%s" % p])]
            else:
                out.append("%s: %s" % (word, NOT_RECORDED))
    return ["From round %d's gate:" % n] + out if out else []


def checks_section_report(r):
    checks = r.lock.get("checks")
    if not checks:
        return ["none configured"]
    ran = [(n, g) for n, g in sorted(r.gates.items()) if isinstance(g.get("checks"), list)]
    if not ran:
        return ["none run yet; locked: %s" % ", ".join(told(as_dict(c).get("name")) for c in as_list(checks))]
    n, g = ran[-1]
    out = ["From round %d's gate:" % n]
    for c in g["checks"]:
        c = as_dict(c)
        if c.get("outcome") == "absent":
            out.append("%s: absent, not run" % told(c.get("name")))
        elif c.get("outcome") == "timeout":
            out += pack(["%s:" % told(c.get("name")), "timeout,", "%ss:" % told(c.get("seconds"))]
                        + words(told(c.get("command"))))
        else:
            out += pack(["%s:" % told(c.get("name")), "%s," % told(c.get("outcome")), "exit", "%s," % told(c.get("exit")),
                         "%ss:" % told(c.get("seconds"))] + words(told(c.get("command"))))
    return out


def not_shown_section(r):
    out = []
    if r.lock.get("source") == "agent":
        out += prose("- source=agent: the requirement and its allow lines reached the lock through the implementer. "
                     "Nothing on disk shows who wrote them.")
    if r.reported or r.verdicts:
        out += prose("- The reviewer's report is written through report.sh, a script either the reviewer or the "
                     "implementer can run: its hash shows the report went through report.sh, not who ran it.")
    if not r.lock.get("checks"):
        out += prose("- No check list: nothing but the reviewer ran the project's tests.")
    out += prose("- The scripts were run by the implementer. Nothing made it run them.")
    return out


def changed_section(r):
    if not r.base:
        return ["git diff --stat <base>: %s" % NOT_RECORDED]
    stat = git(["diff", "--no-color", "--stat", r.base], r.top, check=False)
    out = ["git diff --stat %s:" % r.base]
    out += b2s(stat).rstrip("\n").split("\n") if stat and stat.strip() else ["  no change"] if stat is not None else [
        "  %s: git can't diff against it" % NOT_RECORDED]
    untracked = git(["ls-files", "--others", "--exclude-standard"], r.top, check=False)
    files = b2s(untracked or b"").rstrip("\n").split("\n") if untracked and untracked.strip() else []
    return out + ["Untracked:"] + (["  " + f for f in files] or ["  none"])


def recheck_section(r):
    if not r.base:
        return ["gate.sh --check --base <base>: %s" % NOT_RECORDED]
    path = r.req.get("path") if r.lock.get("source") == "base" else None
    cmd = "bash %s --check --base %s" % (shlex.quote(os.path.join(HERE, "gate.sh")), r.base)
    if isinstance(path, str):
        cmd += " --requirement %s" % shlex.quote(path)
    out = [cmd]
    if inside(os.path.realpath(HERE), os.path.realpath(r.top)):
        out += prose("These scripts sit inside the repo, where the change can edit them: run it from the skill as "
                     "installed in your home directory instead.")
    else:
        out += prose("Run it from the skill as installed in your home directory, not a copy in the repo.")
    out += prose("It runs the integrity gate and the checks again on the tree as it is, with no run and no model. "
                 "Compare the base line it prints with the commit you handed the work off from: the locked base "
                 "came through the implementer's lock.sh call.")
    return out


REPORT_BUILDERS = (outcome_section, requirement_section, base_and_tree_section, scripts_section, rounds_section,
                   last_review_section, reviewer_section, relaxed_section, flagged_section, checks_section_report,
                   not_shown_section, changed_section, recheck_section, goal_section)


def report(run, top, verified):
    """verify.sh --report's lines, before its last: each section under its
    heading, or `none` under it when there's nothing to say. Reads the run's
    files and git, and writes nothing. A section the record is too broken to
    build says so, and the others still print."""
    r = Record(run, top, verified)
    out = ["review-loop report", "Repo: %s" % top, "Run: %s" % run.path, ""]
    for name, build in zip(REPORT_SECTIONS, REPORT_BUILDERS):
        try:
            body = build(r)
        except (AttributeError, KeyError, TypeError, ValueError, IndexError, OSError) as e:
            body = ["%s: the record is unreadable here (%s)" % (NOT_RECORDED, type(e).__name__)]
        out += [heading(name)] + (body or ["none"]) + [""]
    return out


def private_index(top):
    """Point git, for the rest of this process and what it runs, at a copy
    of the repo's index in a temp directory, and return that directory to
    remove; None when there's nowhere outside the repo to put it. Porcelain
    git diff, fingerprint.sh's included, refreshes a stat-dirty index and
    writes it back even with GIT_OPTIONAL_LOCKS=0, and verify.sh writes
    nothing: the copy takes that write. It keeps the index's bytes and
    mtime, so git reads the same entries, judges the same ones racy, and
    prints the same. In a repo with core.splitIndex, git freshens the shared
    index's mtime on any read of the index, whichever index file it reads,
    and that stays git's doing."""
    out = git(["rev-parse", "--git-path", "index"], top, check=False)
    if not out:
        return None
    try:
        tmp = tempfile.mkdtemp(prefix="review-loop-verify-")
    except OSError:
        return None
    if any(inside(os.path.realpath(tmp), d) for d in [os.path.realpath(top)] + git_dirs(top)):
        shutil.rmtree(tmp, ignore_errors=True)
        return None
    copy = os.path.join(tmp, "index")
    try:
        shutil.copy2(os.path.join(top, b2s(out).rstrip("\n")), copy)
    except OSError:
        pass  # no index to copy: git reads the missing copy as the repo has none
    os.environ["GIT_INDEX_FILE"] = copy
    return tmp


def cmd_verify(argv):
    if argv not in ([], ["--report"]):
        raise Exit(2, "usage: verify.sh [--report]", "REVIEW-LOOP ERROR reason=usage")
    need_git("REVIEW-LOOP ERROR reason=no-git")
    top = toplevel()
    if not top:
        raise Exit(1, "REVIEW-LOOP ERROR reason=no-run-dir (not in a git repo)")
    tmp = private_index(top)
    try:
        verify(argv, top)
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


def verify(argv, top):
    if not argv:
        verify_run(current_run(top), top)
    run = current_run(top, required=False)
    if run is None:
        raise Exit(1, "verify.sh: no review-loop run is locked for this repo under %s" % repo_dir(top)[0],
                   "REVIEW-LOOP NO-PASS state=no-run")
    try:
        verify_run(run, top)
    except Exit as e:
        status, last = e.status, e.lines[-1]
    for line in report(run, top, last):
        say(line)
    raise Exit(status, last)


def main(argv):
    commands = {"lock": cmd_lock, "gate": cmd_gate, "report": cmd_report, "verdict": cmd_verdict, "verify": cmd_verify}
    if not argv or argv[0] not in commands:
        sys.stderr.write(__doc__)
        return 2
    try:
        commands[argv[0]](argv[1:])
    except Exit as e:
        for line in e.lines:
            say(line)
        return e.status
    except Signalled as e:
        # The check's group is gone; now end as the signal would have.
        signal.signal(e.signum, signal.SIG_DFL)
        os.kill(os.getpid(), e.signum)
        return 128 + e.signum
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
