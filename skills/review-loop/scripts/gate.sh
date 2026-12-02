#!/usr/bin/env bash
# Opens the next review round, every round before the reviewer: checks the
# lock, fingerprints the tree, applies the stop rules and the integrity gate
# (deleted tests, tests removed from a file, added skip markers, CI,
# test-runner and gate configuration changes, changes to the paths the
# base's protected.txt names, and the requirement file a --base-file lock
# read, changed or removed), runs the project's checks the lock holds, and
# the integrity gate again on any tree they change, then writes the round's
# gate.json and the reviewer's prompt.md.
# No model, and no network but what a check uses. Prints GATE pass … last, or
# GATE fail / a REVIEW-LOOP line.
#
# --check needs no run: it re-runs the integrity gate and the checks on the
# working tree against the merge base of <rev> and HEAD, by the rules at
# <rev>, and writes only in a temp directory. Prints GATE … mode=check last.
# --version prints the scripts' id.
#
#   bash scripts/gate.sh [--reviewer claude|codex] [--notes <file>]    (from the repo)
#   bash scripts/gate.sh --check --base <rev> [--requirement <path>]  (from the repo)
#   bash scripts/gate.sh --version
#
# Before anything here runs, the Python below, the same in gate.sh,
# verdict.sh and report.sh, works out the scripts' id: a sha256 over the files beside this
# one, as review_loop.py's scripts_id does. A run is judged by the scripts
# that locked it, so when theirs differ from the id lock.json holds, it runs
# the copy lock.sh kept in the run instead, and says so. Either way it passes
# its own id on, as REVIEW_LOOP_CALLED, and the record keeps it as `called`,
# beside the id of the copy that ran. gate.sh --check has
# no run: from a copy git tracks inside the repo, it runs the copy at --base
# when this one differs; from one inside the repo git doesn't track, it says
# it can't compare. It's here, not in review_loop.py, so an edit there can't
# skip it; an edit to this file can, and the ids lock.sh printed show it.
read -r -d '' PICK <<'PY'
import hashlib, json, os, subprocess, sys, tempfile
here, cmd, args = os.path.realpath(sys.argv[1]), sys.argv[2], sys.argv[3:]
NAMES = ("fingerprint.sh", "gate.sh", "lock.sh", "report.sh", "review_loop.py", "verdict.sh", "verify.sh")


def ident(read):
    h = hashlib.sha256()
    try:
        for n in NAMES:
            d = read(n)
            h.update(n.encode() + b"\0%d\0" % len(d) + d)
    except (OSError, TypeError):
        return None
    return h.hexdigest()[:12]


def own(n):
    with open(os.path.join(here, n), "rb") as f:
        return f.read()


GITS = [g for g in [os.environ.get("REVIEW_LOOP_GIT"), "git", "/Library/Developer/CommandLineTools/usr/bin/git",
                    "/Applications/Xcode.app/Contents/Developer/usr/bin/git"] if g]


def runs(g):
    try:
        return subprocess.run([g, "--version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    except OSError:
        return False


G = next((g for g in GITS if runs(g)), None)


def git(*a, cwd=None):
    if G is None:
        return None
    p = subprocess.run([G] + list(a), cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                       env=dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0"))
    return p.stdout if p.returncode == 0 else None


def say(line):
    sys.stdout.buffer.write(line.encode("utf-8", "surrogateescape") + b"\n")
    sys.stdout.flush()


def run(d):
    # The id of the scripts this was called from, which review_loop.py
    # records as `called` beside the id of the copy that runs.
    if mine:
        os.environ["REVIEW_LOOP_CALLED"] = mine
    else:
        os.environ.pop("REVIEW_LOOP_CALLED", None)
    os.execv(sys.executable, [sys.executable, os.path.join(d, "review_loop.py"), cmd] + args)


mine = ident(own)
top = git("rev-parse", "--show-toplevel")
top = top.rstrip(b"\n") if top else None
if args == ["--version"]:
    run(here)
if cmd == "gate" and "--check" in args:
    # No run to take a copy from: a copy git tracks in the repo is judged
    # by the one at --base, since the change can edit it.
    say("review-loop scripts %s" % mine)
    rtop = os.path.realpath(os.fsdecode(top)) if top else None
    if rtop and (here == rtop or here.startswith(rtop.rstrip("/") + "/")):
        rel = os.path.relpath(here, rtop)
        paths = [n if rel == "." else rel + "/" + n for n in NAMES]
        # From the top: paths are the top's, wherever --check is run from.
        if not git("ls-files", "-z", "--", *paths, cwd=rtop):
            say("%s.sh: these scripts sit inside the repo and git doesn't track them, so there's nothing at the "
                "base to compare them with; running them as they are. Run --check from the skill as installed "
                "outside the repo to be sure what runs." % cmd)
            run(here)
        rev = args[args.index("--base") + 1] if "--base" in args[:-1] else None
        sha = git("rev-parse", "--verify", "--quiet", rev + "^{commit}") if rev and not rev.startswith("-") else None
        if not sha:
            run(here)
        sha = sha.decode().strip()
        at = dict((n, git("cat-file", "blob", "%s:%s" % (sha, p), cwd=rtop)) for n, p in zip(NAMES, paths))
        if any(v is None for v in at.values()):
            say("%s.sh: these scripts are tracked in the repo but not all at %s, so there's no copy there to run "
                "instead; run --check from the skill as installed outside the repo" % (cmd, sha))
            say("GATE fail mode=check reason=usage findings=0")
            sys.exit(2)
        theirs = ident(at.get)
        if theirs != mine:
            tmp = tempfile.mkdtemp(prefix="review-loop-check-")
            os.mkdir(os.path.join(tmp, "scripts"))
            for n, data in at.items():
                with open(os.path.join(tmp, "scripts", n), "wb") as f:
                    f.write(data)
            say("%s.sh: scripts differ from %s (%s, at %s %s); running the copy at %s, from %s"
                % (cmd, sha, mine, sha[:12], theirs, sha[:12], os.path.join(tmp, "scripts")))
            os.environ["REVIEW_LOOP_CHECK_DIR"] = tmp
            os.execvp("bash", ["bash", os.path.join(tmp, "scripts", cmd + ".sh")] + args)
    run(here)
# A run is judged by the scripts that locked it: theirs differ → the copy
# lock.sh kept in the run.
if top:
    root = os.path.abspath(os.environ.get("REVIEW_LOOP_HOME")
                           or os.path.join(os.environ.get("TMPDIR") or "/tmp", "review-loop"))
    rdir = os.path.join(root, hashlib.sha256(top).hexdigest()[:16])
    try:
        with open(os.path.join(rdir, "current"), "rb") as f:
            name = f.read().decode("utf-8", "surrogateescape").strip()
        with open(os.path.join(rdir, name, "lock.json"), "rb") as f:
            locked = json.loads(f.read().decode("utf-8", "surrogateescape"))["scripts"]["id"]
    except (OSError, ValueError, KeyError, TypeError):
        locked = None
    copy = os.path.join(rdir, name, "scripts") if locked else None
    # A copy from before report.sh has none: report.sh then runs as it is.
    if (isinstance(locked, str) and locked != mine and "/" not in name
            and all(os.path.isfile(os.path.join(copy, f)) for f in ("review_loop.py", cmd + ".sh"))):
        say("%s.sh: scripts changed since lock (%s, locked %s); running the locked copy" % (cmd, mine, locked))
        here = copy
run(here)
PY
exec python3 -c "$PICK" "$(dirname "$0")" gate "$@"
