# Sourced by lock.test.sh, gate.test.sh, verdict.test.sh, verify.test.sh,
# checks.test.sh, base-file.test.sh, protected.test.sh, check.test.sh,
# scripts.test.sh, report.test.sh and report-sh.test.sh:
# a throwaway work dir, a fake gh, and helpers to build a repo and run the
# scripts in it. Offline. The work dir's path has a space and a non-ASCII
# name, so every test runs the scripts on such paths.

SKILL_DIR="$(cd "$(dirname "$0")/.." && pwd)"
SCRIPTS="$SKILL_DIR/scripts"
WORK_ROOT="$(mktemp -d)"
WORK="$WORK_ROOT/w ork-café"
mkdir -p "$WORK/bin" "$WORK/gh"
# BG_PIDS: background processes a test starts, such as lock.test.sh's stub
# API servers, stopped on exit.
BG_PIDS=""
trap 'for p in $BG_PIDS; do kill "$p" 2>/dev/null; done; chmod -R u+w "$WORK_ROOT" 2>/dev/null; rm -rf "$WORK_ROOT"' EXIT

pass=0
fail=0
ok()  { pass=$((pass + 1)); echo "  ok   $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }
# check <name> <command…> — ok if the command succeeds, else bad with $OUT.
check() { local name="$1"; shift; if "$@"; then ok "$name"; else bad "$name" "rc=$RC ${OUT:-}"; fi; }
finish() { echo; echo "$pass passed, $fail failed"; [ "$fail" -eq 0 ]; }

export REVIEW_LOOP_HOME="$WORK/home dir"
export GIT_CONFIG_GLOBAL="$WORK/gitconfig" GIT_CONFIG_NOSYSTEM=1
printf '[user]\n\tname = t\n\temail = t@example.com\n[init]\n\tdefaultBranch = main\n[commit]\n\tgpgsign = false\n' > "$GIT_CONFIG_GLOBAL"

# The fake gh answers `gh api [--hostname h] [--paginate] <path>` from
# $GH_FIXTURES/<path, / as _>.json, and logs each call to $GH_LOG. It refuses
# `issue view`, `pr view` and `api graphql`, as a Claude Code cloud session
# refuses GraphQL, so a test passes only if the scripts use REST alone.
export GH_FIXTURES="$WORK/gh" GH_LOG="$WORK/gh.log"
cat > "$WORK/bin/gh" <<'EOF'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$GH_LOG"
case "$1 ${2:-}" in
  "issue view" | "pr view" | "api graphql")
    echo "HTTP 403: GitHub GraphQL is not available from Claude Code sessions; use the REST API" >&2; exit 1 ;;
esac
[ "$1" = api ] || { echo "fake gh: only api is served" >&2; exit 1; }
shift
path=
while [ $# -gt 0 ]; do
  case "$1" in
    --hostname) shift 2 ;;
    -*) shift ;;
    *) path="$1"; shift ;;
  esac
done
f="$GH_FIXTURES/$(printf '%s' "$path" | tr '/' '_').json"
[ -f "$f" ] || { echo "gh: Not Found (HTTP 404) $path" >&2; exit 1; }
cat "$f"
EOF
chmod +x "$WORK/bin/gh"
export PATH="$WORK/bin:$PATH"

# new_repo <dir> — a repo on main, one commit: calc.py and tests/test_calc.py.
# Sets REPO.
new_repo() {
  REPO="$1"
  mkdir -p "$REPO/tests"
  printf 'def divide(a, b):\n    return a / b\n' > "$REPO/calc.py"
  printf 'from calc import divide\n\n\ndef test_divides():\n    assert divide(6, 3) == 2\n' > "$REPO/tests/test_calc.py"
  (cd "$REPO" && git init -q && git add -A && git commit -qm init)
}

# commit_all <message> — commit everything in $REPO.
commit_all() { (cd "$REPO" && git add -A && git commit -qm "$1"); }

# run <script> [args…] — run scripts/<script> from $REPO. Sets OUT (stdout
# and stderr), RC, and LAST (the last line).
run() {
  local s="$1"; shift
  OUT="$(cd "$REPO" && bash "$SCRIPTS/$s" "$@" 2>&1)"; RC=$?
  LAST="$(printf '%s\n' "$OUT" | tail -n 1)"
}

# fp — the tree's fingerprint. GIT_OPTIONAL_LOCKS=0, as the scripts run git,
# so the test's own git status doesn't refresh .git/index.
fp() { (cd "$REPO" && GIT_OPTIONAL_LOCKS=0 bash "$SCRIPTS/fingerprint.sh" 2>/dev/null); }

# git_snapshot — every file under $REPO/.git with its sha256 and mtime.
git_snapshot() {
  python3 -c 'import hashlib, os, sys
for d, _, files in sorted(os.walk(sys.argv[1])):
    for f in sorted(files):
        p = os.path.join(d, f)
        print(p, os.stat(p).st_mtime_ns, hashlib.sha256(open(p, "rb").read()).hexdigest())' "$REPO/.git"
}

# run_dir — the repo's current run, from the last LOCK line's run=.
run_dir() { printf '%s\n' "$LOCKED" | sed -n 's/^LOCK .* run=//p'; }

# try_lock [args…] — lock.sh with a text requirement unless args are given.
# Sets LOCKED to its status line and RUN to the run dir. With no run, RUN is
# a path in $WORK that doesn't exist, so a test that goes on reads nothing
# and writes nothing outside $WORK.
try_lock() {
  if [ $# -eq 0 ]; then
    printf 'divide(a, 0) must raise ValueError.\n' > "$WORK/req.txt"
    set -- --text-file "$WORK/req.txt"
  fi
  run lock.sh "$@"; LOCKED="$LAST"; RUN="$(run_dir)"
  [ -n "$RUN" ] || RUN="$WORK/no run"
}

# lock [args…] — try_lock, for a lock that must succeed: no run is a failure.
lock() {
  try_lock "$@"
  [ -d "$RUN" ] || bad "lock.sh $* locked no run" "rc=$RC $OUT"
}

# report <verdict line> [tree] — the open round's report, with the tree as
# fingerprint.sh prints it now unless one is given, written as the reviewer
# writes it: piped into report.sh. Sets REPORT, and WROTE to report.sh's
# last line.
report() {
  local n
  n="$(printf '%s\n' "$GATED" | sed -n 's/^GATE pass round=\([0-9]*\) .*/\1/p')"
  REPORT="$RUN/round-$n/report.md"
  WROTE="$(printf '## Verdict\n%s\nTree: %s\n\n## Test runs\nnone\n' "$1" "${2:-$(fp)}" \
    | (cd "$REPO" && bash "$SCRIPTS/report.sh" 2>&1) | tail -n 1)"
}

# gate [args…] — gate.sh; sets GATED to its last line.
gate() { run gate.sh "$@"; GATED="$LAST"; }

# round <verdict line> — change the tree, gate it, report the verdict, and
# read it: one whole round.
EDITS=0
round() {
  EDITS=$((EDITS + 1)); echo "# edit $EDITS" >> "$REPO/calc.py"
  gate; report "$1"; run verdict.sh
}
