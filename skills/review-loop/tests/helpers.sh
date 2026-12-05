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

# test-first-code-review's report.sh, which the reviewer pipes its reply
# through before this skill's report.sh reads the block it adds.
TFCR_REPORT="$SKILL_DIR/../test-first-code-review/scripts/report.sh"

# reply <verdict line> [tree] — a reviewer's reply with that verdict line,
# and the claims and findings that verdict needs, so test-first-code-review's
# report.sh accepts it: a met claim, a fix finding, a not met claim, or
# Missing: and Run: lines.
reply() {
  local v extra
  v="$(printf '%s' "$1" | tr -d '*_')"
  case "$v" in
    "Meets requirement, fixes required"*) extra='## Requirement\n- [met] divide(a, 0) raises ValueError\n\n## Findings\n1. **[fix]** `out.txt` — the test run leaves it\n' ;;
    "Meets requirement"*) extra='## Requirement\n- [met] divide(a, 0) raises ValueError\n\n## Findings\n1. **[pre-existing]** `calc.py:2` — an old bug\n' ;;
    "Does not meet requirement"*) extra='## Requirement\n- [not met] divide(a, 0) raises ValueError\n' ;;
    "Cannot determine"*) extra='' ;;
    *) extra='' ;;
  esac
  case "$v" in
    "Cannot determine"*) printf '## Verdict\n%s\nMissing: acme_numerics\nRun: pip install -r requirements.txt\nTree: %s\n\n## Test runs\nnone\n' "$1" "${2:-$(fp)}" ;;
    *) printf '## Verdict\n%s\nTree: %s\n\n## Test runs\n| make test | working tree | 1 passed |\n\n' "$1" "${2:-$(fp)}"; printf '%b' "$extra" ;;
  esac
}

# chained — stdin through test-first-code-review's report.sh, then this
# skill's, from $REPO, as the round's prompt has the reviewer run them.
chained() { (cd "$REPO" && bash "$TFCR_REPORT" | bash "$SCRIPTS/report.sh" 2>&1); }

# report <verdict line> [tree] — the open round's report, with the tree as
# fingerprint.sh prints it now unless one is given, written as the reviewer
# writes it: piped through both report.sh scripts. Sets REPORT, and WROTE to
# report.sh's last line.
report() {
  local n
  n="$(printf '%s\n' "$GATED" | sed -n 's/^GATE pass round=\([0-9]*\) .*/\1/p')"
  REPORT="$RUN/round-$n/report.md"
  WROTE="$(reply "$1" "${2:-}" | chained | tail -n 1)"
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

# A state.json in a shape the scripts can't read, for gate.test.sh,
# verdict.test.sh, report-sh.test.sh and verify.test.sh.

# set_state <python statements on st> — rewrite the run's state.json.
set_state() {
  python3 - "$RUN/state.json" "$1" <<'PY'
import json, sys
p = sys.argv[1]
with open(p) as f:
    st = json.load(f)
exec(sys.argv[2])
with open(p, "w") as f:
    json.dump(st, f)
PY
}

# at_stage <stage> <dir> — a new repo and run under $WORK/<dir>, only
# locked (locked), with round 1 open (open), or with round 1 passed (passed).
at_stage() {
  new_repo "$WORK/$2"; lock
  [ "$1" = locked ] && return
  echo "# change" >> "$REPO/calc.py"; gate
  [ "$1" = open ] && return
  report "Meets requirement"; run verdict.sh
}

# run_script <script> — run it as run does; report.sh gets a well-shaped
# report on stdin.
run_script() {
  if [ "$1" = report.sh ]; then
    OUT="$(reply "Meets requirement" | chained)"; RC=$?
    LAST="$(printf '%s\n' "$OUT" | tail -n 1)"
  else
    run "$1"
  fi
}

# tampered <name> — the last run ended on REVIEW-LOOP TAMPERED <state.json>,
# non-zero, with no traceback and no no-run-dir.
tampered() {
  if [ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP TAMPERED $RUN/state.json" ] \
     && ! printf '%s\n' "$OUT" | grep -q -e Traceback -e 'reason=no-run-dir'; then
    ok "$1"
  else
    bad "$1" "rc=$RC $OUT"
  fi
}

# bad_state_cases <script> <stage…> — at each stage, a state.json missing
# round and one whose terminal is 5, then one that isn't JSON and one
# deleted, each end the script on REVIEW-LOOP TAMPERED <state.json>.
bad_state_cases() {
  local script="$1" stage how i=0; shift
  for stage in "$@"; do
    for how in 'del st["round"]' 'st["terminal"] = 5' 'BROKEN' 'DELETED'; do
      i=$((i + 1)); at_stage "$stage" "bad state $script $i"
      case "$how" in
        BROKEN) printf '{broken' > "$RUN/state.json" ;;
        DELETED) rm "$RUN/state.json" ;;
        *) set_state "$how" ;;
      esac
      run_script "$script"
      tampered "$script, a run $stage, state.json $how → REVIEW-LOOP TAMPERED <state.json>, non-zero, no traceback"
    done
  done
}

# same_state_cases <script> <stage…> — at each stage, the script's output on
# the state.json the scripts wrote is its output once gate_fails, which a run
# locked before it existed lacks, is removed: the run's files are put back
# between the two, so nothing else differs. Locked or open, that state.json
# is a fresh run's shape, terminal and last null; passed, terminal and last
# hold the PASS line, so the case is a passed run without gate_fails.
same_state_cases() {
  local script="$1" stage i=0 want; shift
  for stage in "$@"; do
    i=$((i + 1)); at_stage "$stage" "same state $script $i"
    python3 -c 'import json, sys
st = json.load(open(sys.argv[1]))
if sys.argv[2] == "passed":
    ok = isinstance(st.get("terminal"), str) and st["terminal"].startswith("REVIEW-LOOP PASS ") and st.get("last") == st["terminal"]
else:
    ok = "terminal" in st and "last" in st and st["terminal"] is None and st["last"] is None
sys.exit(0 if ok else 1)' "$RUN/state.json" "$stage" \
      || bad "$script, a run $stage: terminal and last aren't what a $stage run holds" "$(cat "$RUN/state.json")"
    rm -rf "$WORK/saved run"; cp -a "$RUN" "$WORK/saved run"
    run_script "$script"; want="$OUT"
    case "$LAST" in "REVIEW-LOOP TAMPERED"*) bad "$script, a run $stage, well formed: TAMPERED" "$OUT" ;; esac
    rm -rf "$RUN"; cp -a "$WORK/saved run" "$RUN"
    set_state 'del st["gate_fails"]'
    run_script "$script"
    [ "$OUT" = "$want" ] && ok "$script, a run $stage: no gate_fails gives the same output as a fresh state.json" \
      || bad "$script, a run $stage, no gate_fails" "$(diff <(echo "$want") <(echo "$OUT"))"
  done
}
