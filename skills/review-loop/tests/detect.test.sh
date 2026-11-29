#!/usr/bin/env bash
# Tests for skills/review-loop/scripts/detect.sh. Offline: a fake `herdr`
# on PATH stands in for the real one, and each case runs in a scrubbed env.
#
#   bash skills/review-loop/tests/detect.test.sh
set -uo pipefail

SKILL_DIR="$(cd "$(dirname "$0")/.." && pwd)"
DETECT="$SKILL_DIR/scripts/detect.sh"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

pass=0
fail=0
ok()   { pass=$((pass + 1)); echo "  ok   $1"; }
bad()  { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }

# A fake herdr. `status server` exits with $FAKE_HERDR_RC. `--version`
# prints "herdr $FAKE_HERDR_VERSION" (default 0.9.5). `pane current --current`
# prints $FAKE_PANE_JSON and exits $FAKE_PANE_RC, like the real one, which
# resolves the caller from $HERDR_PANE_ID. Each call is logged to $CALLS.
mkdir -p "$WORK/bin" "$WORK/nobin"
CALLS="$WORK/calls"
cat > "$WORK/bin/herdr" <<'EOF'
#!/usr/bin/env bash
echo "$*" >> "$CALLS"
case "$*" in
  "status server") exit "${FAKE_HERDR_RC:-0}" ;;
  "--version") echo "herdr ${FAKE_HERDR_VERSION:-0.9.5}" ;;
  "pane current --current")
    [ -n "${FAKE_PANE_JSON:-}" ] && printf '%s\n' "$FAKE_PANE_JSON"
    exit "${FAKE_PANE_RC:-0}" ;;
  *) exit 64 ;;
esac
EOF
chmod +x "$WORK/bin/herdr"

# expect <name> <want> <bin-dir> [VAR=value...] — run detect.sh with only
# PATH and the given vars set. Passes only if it exits 0 and prints <want>.
expect() {
  local name="$1" want="$2" bin="$3"; shift 3
  local got rc=0
  : > "$CALLS"
  got="$(env -i PATH="$bin:/usr/bin:/bin" CALLS="$CALLS" "$@" bash "$DETECT" 2>&1)" || rc=$?
  if [ "$rc" -eq 0 ] && [ "$got" = "$want" ]; then
    ok "$name"
  else
    bad "$name" "exit $rc, output: $got"
  fi
}

expect "no HERDR_ENV → standalone" \
  standalone "$WORK/bin" HERDR_WORKSPACE_ID=w42
expect "HERDR_ENV not 1 → standalone" \
  standalone "$WORK/bin" HERDR_ENV=0 HERDR_WORKSPACE_ID=w42
expect "no workspace id → standalone" \
  standalone "$WORK/bin" HERDR_ENV=1
expect "herdr not installed → standalone" \
  standalone "$WORK/nobin" HERDR_ENV=1 HERDR_WORKSPACE_ID=w42
expect "server not answering → standalone" \
  standalone "$WORK/bin" HERDR_ENV=1 HERDR_WORKSPACE_ID=w42 FAKE_HERDR_RC=1
expect "inside a live Herdr pane → herdr <workspace> <reviewer>" \
  "herdr w42 reviewer-w42" "$WORK/bin" HERDR_ENV=1 HERDR_WORKSPACE_ID=w42
expect "uppercase workspace id → reviewer name in lowercase, id as is" \
  "herdr w1M reviewer-w1m" "$WORK/bin" HERDR_ENV=1 HERDR_WORKSPACE_ID=w1M

# The pane Codex ran in during the PR #31 test: launched in w9, moved to w1S.
moved='{"id":"cli:pane:current","result":{"type":"pane_current","pane":{"pane_id":"w1S:p2","terminal_id":"t5","workspace_id":"w1S","tab_id":"w1S:t1","focused":false,"agent_status":"working"}}}'
expect "moved pane → the workspace Herdr reports, not the stale variable" \
  "herdr w1S reviewer-w1s" "$WORK/bin" HERDR_ENV=1 HERDR_WORKSPACE_ID=w9 \
  HERDR_PANE_ID=w9:p3 FAKE_PANE_JSON="$moved"
expect "no workspace variable, Herdr reports one → that workspace" \
  "herdr w1S reviewer-w1s" "$WORK/bin" HERDR_ENV=1 \
  HERDR_PANE_ID=w9:p3 FAKE_PANE_JSON="$moved"
expect "preview build of a new enough version → asks Herdr" \
  "herdr w1S reviewer-w1s" "$WORK/bin" HERDR_ENV=1 HERDR_WORKSPACE_ID=w9 \
  HERDR_PANE_ID=w9:p3 FAKE_PANE_JSON="$moved" FAKE_HERDR_VERSION=0.9.6-preview.4
expect "exactly 0.8.2 → asks Herdr" \
  "herdr w1S reviewer-w1s" "$WORK/bin" HERDR_ENV=1 HERDR_WORKSPACE_ID=w9 \
  HERDR_PANE_ID=w9:p3 FAKE_PANE_JSON="$moved" FAKE_HERDR_VERSION=0.8.2
expect "pane current fails → falls back to the variable" \
  "herdr w9 reviewer-w9" "$WORK/bin" HERDR_ENV=1 HERDR_WORKSPACE_ID=w9 \
  HERDR_PANE_ID=w9:p3 FAKE_PANE_JSON='{"id":"cli:pane:current","error":{"code":"pane_not_found","message":"pane not found"}}' FAKE_PANE_RC=1
expect "pane current prints no JSON → falls back to the variable" \
  "herdr w9 reviewer-w9" "$WORK/bin" HERDR_ENV=1 HERDR_WORKSPACE_ID=w9 \
  HERDR_PANE_ID=w9:p3 FAKE_PANE_JSON='not json'
expect "pane current JSON without workspace_id → falls back to the variable" \
  "herdr w9 reviewer-w9" "$WORK/bin" HERDR_ENV=1 HERDR_WORKSPACE_ID=w9 \
  HERDR_PANE_ID=w9:p3 FAKE_PANE_JSON='{"result":{"type":"pane_current","pane":{"pane_id":"w1S:p2"}}}'
expect "workspace_id that isn't an id → falls back to the variable" \
  "herdr w9 reviewer-w9" "$WORK/bin" HERDR_ENV=1 HERDR_WORKSPACE_ID=w9 \
  HERDR_PANE_ID=w9:p3 FAKE_PANE_JSON='{"result":{"pane":{"workspace_id":"w1 S; rm"}}}'
expect "pane current fails, no variable → standalone" \
  standalone "$WORK/bin" HERDR_ENV=1 HERDR_PANE_ID=w9:p3 FAKE_PANE_RC=1

# never_asked <name> — passes if the last run didn't call `pane current`, which
# would answer with the UI-focused pane, maybe another client's.
never_asked() {
  if grep -q '^pane current' "$CALLS"; then
    bad "$1" "called: $(tr '\n' ';' < "$CALLS")"
  else
    ok "$1"
  fi
}
expect "no HERDR_PANE_ID → the variable" \
  "herdr w9 reviewer-w9" "$WORK/bin" HERDR_ENV=1 HERDR_WORKSPACE_ID=w9 \
  FAKE_PANE_JSON="$moved"
never_asked "no HERDR_PANE_ID → doesn't ask Herdr for the current pane"
expect "Herdr older than 0.8.2 → the variable" \
  "herdr w9 reviewer-w9" "$WORK/bin" HERDR_ENV=1 HERDR_WORKSPACE_ID=w9 \
  HERDR_PANE_ID=w9:p3 FAKE_PANE_JSON="$moved" FAKE_HERDR_VERSION=0.8.1
never_asked "Herdr older than 0.8.2 → doesn't ask Herdr for the current pane"
expect "unreadable version → the variable" \
  "herdr w9 reviewer-w9" "$WORK/bin" HERDR_ENV=1 HERDR_WORKSPACE_ID=w9 \
  HERDR_PANE_ID=w9:p3 FAKE_PANE_JSON="$moved" FAKE_HERDR_VERSION=dev
never_asked "unreadable version → doesn't ask Herdr for the current pane"

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
