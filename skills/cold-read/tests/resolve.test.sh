#!/usr/bin/env bash
# Offline tests for scripts/resolve.sh: which document a cold read reads, in a
# throwaway repo, with a fake `gh` on PATH for the issues.
#
#   bash skills/cold-read/tests/resolve.test.sh
set -uo pipefail

SKILL="$(cd "$(dirname "$0")/.." && pwd)"
RESOLVE="$SKILL/scripts/resolve.sh"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/cold-read-resolve.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT

pass=0
fail=0
ok()  { pass=$((pass + 1)); echo "  ok   $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }

# A repo whose origin is on github.com, with two documents in docs/.
REPO="$WORK/repo"
mkdir -p "$REPO/docs" "$WORK/bin" "$WORK/into"
printf '# Dedupe\n' > "$REPO/docs/dedupe.md"
printf '# Totals\n' > "$REPO/docs/totals.md"
printf '# Spaced\n' > "$REPO/docs/a b.md"
git -C "$REPO" init -q
git -C "$REPO" remote add origin https://github.com/example-org/ledger.git
git -C "$REPO" add -A && git -C "$REPO" -c user.name=t -c user.email=t@t commit -qm fixture

# A fake gh: `gh api repos/<o>/<r>/issues/<n>` answers 7 as an issue, 8 as a
# pull request, and fails for anything else. Each call is logged.
cat > "$WORK/bin/gh" <<'EOF'
#!/usr/bin/env bash
echo "$*" >> "$GH_LOG"
case "$*" in
  "api repos/example-org/ledger/issues/7"|"api repos/other/repo/issues/7")
    echo '{"number":7,"title":"Exact totals","body":"Totals print floats.\r\nFix them."}' ;;
  "api repos/example-org/ledger/issues/8")
    echo '{"number":8,"title":"A PR","body":"x","pull_request":{"url":"u"}}' ;;
  *) echo "gh: Not Found (HTTP 404)" >&2; exit 1 ;;
esac
EOF
chmod +x "$WORK/bin/gh"
export GH_LOG="$WORK/gh.log"

# run <args...> — resolve.sh's output, from the repo, with the fake gh; its
# exit status in $rc.
run() { out="$(cd "$REPO" && PATH="$WORK/bin:$PATH" bash "$RESOLVE" "$@" 2>&1)"; rc=$?; }

# is <label> <want> <args...> — prints exactly <want>, one line, exit 0.
is() {
  local label="$1" want="$2"; shift 2
  run "$@"
  [ "$rc" -eq 0 ] && [ "$out" = "$want" ] && ok "$label" || bad "$label" "rc=$rc $out"
}

echo "DOCUMENT"
is "a relative path to a file" "DOCUMENT $REPO/docs/dedupe.md" docs/dedupe.md
is "an absolute path" "DOCUMENT $REPO/docs/totals.md" "$REPO/docs/totals.md"
is "a path in backticks" "DOCUMENT $REPO/docs/dedupe.md" '`docs/dedupe.md`'
is "a path with a space, whole" "DOCUMENT $REPO/docs/a b.md" "docs/a b.md"
is "a path with a space, quoted" "DOCUMENT $REPO/docs/a b.md" '"docs/a b.md"'

echo "an issue"
: > "$GH_LOG"
is "#7 is fetched from origin's repo into --into" "DOCUMENT $WORK/into/example-org-ledger-7.md" --into "$WORK/into" "#7"
[ "$(cat "$GH_LOG")" = "api repos/example-org/ledger/issues/7" ] \
  && ok "through gh api repos/<owner>/<repo>/issues/<n>" || bad "the gh call" "$(cat "$GH_LOG")"
[ "$(cat "$WORK/into/example-org-ledger-7.md")" = "$(printf '# Exact totals\n\nTotals print floats.\r\nFix them.')" ] \
  && ok "the file holds the title as a # line, a blank line, then the body" || bad "the issue file" "$(cat -A "$WORK/into/example-org-ledger-7.md")"
is "<owner>/<repo>#<n>" "DOCUMENT $WORK/into/other-repo-7.md" --into "$WORK/into" other/repo#7
is "its github.com URL" "DOCUMENT $WORK/into/example-org-ledger-7.md" --into "$WORK/into" https://github.com/example-org/ledger/issues/7
run "#7"
case "$out" in
  "DOCUMENT ${TMPDIR:-/tmp}/cold-read."*/example-org-ledger-7.md) ok "with no --into, a new directory under \$TMPDIR" ;;
  *) bad "no --into" "$out" ;;
esac
[ -z "$(git -C "$REPO" status --porcelain --ignored)" ] && ok "nothing is written in the working tree" \
  || bad "the working tree" "$(git -C "$REPO" status --porcelain --ignored)"

echo "COLD-READ unavailable"
is "a path with no file" "COLD-READ unavailable reason=no-file" docs/rollout.md
is "one word, taken for a path with no file" "COLD-READ unavailable reason=no-file" hello
is "a pull request, by its URL" "COLD-READ unavailable reason=not-a-document" https://github.com/example-org/ledger/pull/8
is "a pull request, by its number" "COLD-READ unavailable reason=not-a-document" --into "$WORK/into" "#8"
[ ! -e "$WORK/into/example-org-ledger-8.md" ] && ok "a pull request is written nowhere" || bad "the PR" "written"
is "a bare number" "COLD-READ unavailable reason=not-a-document" 7
is "a host other than github.com" "COLD-READ unavailable reason=not-a-document" https://gitlab.com/example-org/ledger/-/issues/7
is "an issue gh can't fetch" "COLD-READ unavailable reason=fetch-failed" "#9"
mkdir -p "$WORK/no-origin"
out="$(cd "$WORK/no-origin" && PATH="$WORK/bin:$PATH" bash "$RESOLVE" "#7" 2>&1)"; rc=$?
[ "$rc" -eq 0 ] && [ "$out" = "COLD-READ unavailable reason=fetch-failed" ] \
  && ok "#<n> with no origin can't be fetched" || bad "no origin" "rc=$rc $out"
# A PATH with what the script needs but gh.
mkdir -p "$WORK/no-gh"
for t in python3 git dirname; do ln -s "$(command -v "$t")" "$WORK/no-gh/$t"; done
out="$(cd "$REPO" && PATH="$WORK/no-gh" "$BASH" "$RESOLVE" "#7" 2>&1)"; rc=$?
[ "$rc" -eq 0 ] && [ "$out" = "COLD-READ unavailable reason=fetch-failed" ] \
  && ok "no gh at all" || bad "no gh" "rc=$rc $out"
is "--no-reader, whatever was given" "COLD-READ unavailable reason=no-reader" --no-reader docs/dedupe.md
is "--no-reader with no arguments" "COLD-READ unavailable reason=no-reader" --no-reader ""

echo "ASK"
is "no arguments" "ASK reason=none" ""
is "blank arguments" "ASK reason=none" "   "
is "none at all" "ASK reason=none"
is "two paths" "ASK reason=several" "docs/dedupe.md docs/totals.md"
is "a directory" "ASK reason=several" docs
is "text that is not one document" "ASK reason=several" "Totals print floats; make them exact, and keep the ledger format."
is "unbalanced quotes" "ASK reason=several" "it's the ledger doc"

echo "usage"
run docs/dedupe.md docs/totals.md
[ "$rc" -eq 2 ] && ok "two words, unquoted, is wrong usage" || bad "two words" "rc=$rc $out"

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
