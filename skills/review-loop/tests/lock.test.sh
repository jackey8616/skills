#!/usr/bin/env bash
# Tests for skills/review-loop/scripts/lock.sh: what it fetches and how, what
# the lock records, where the run lives, a run that takes over from an
# unfinished one, and where an allow line came from, through every script.
# Offline: a fake gh on PATH, in throwaway repos.
#
#   bash skills/review-loop/tests/lock.test.sh
set -uo pipefail
. "$(dirname "$0")/helpers.sh"

echo "SKILL.md"
for form in '${CLAUDE_SKILL_DIR}/scripts/lock.sh' '$HOME/.agents/skills/review-loop/scripts/lock.sh'; do
  grep -qF "$form" "$SKILL_DIR/SKILL.md" && ok "SKILL.md runs $form" || bad "SKILL.md runs $form" "not found"
done

# An issue, its comments over two pages, a PR that closes it and one more
# issue, and that issue. Bodies hold CRLFs, non-ASCII, and shell syntax, to
# show they're stored as fetched; allow lines sit in bodies and a comment.
python3 - "$GH_FIXTURES" <<'PY'
import json, os, sys
d = sys.argv[1]
def put(path, value):
    open(os.path.join(d, path.replace("/", "_") + ".json"), "w").write(json.dumps(value))
put("repos/acme/widgets/issues/7", {
    "title": "divide by zero: raise ValueError, not ZeroDivisionError",
    "html_url": "https://github.com/acme/widgets/issues/7",
    "body": "divide(a, 0) must raise ValueError.\r\n\r\nNot `$HOME` or $(whoami): café ✓\r\nreview-loop-allow: tests/old_*.py\r\n  review-loop-allow:   ci/**  \r\n"})
put("repos/acme/widgets/issues/7/comments", [
    {"user": {"login": "ann"}, "created_at": "2026-01-01T00:00:00Z", "body": "First comment, page one."}])
# The second page of comments: gh --paginate prints each page's array in turn.
open(os.path.join(d, "repos_acme_widgets_issues_7_comments.json"), "a").write(json.dumps([
    {"user": {"login": "bob"}, "created_at": "2026-01-02T00:00:00Z",
     "body": "Second comment, page two.\nreview-loop-allow: everything/**"}]))
put("repos/acme/widgets/pulls/9", {
    "title": "Raise ValueError on a zero divisor",
    "html_url": "https://github.com/acme/widgets/pull/9",
    "body": "Fixes #7, and closes acme/other#3.\r\nreview-loop-allow: docs/**\r\n"})
put("repos/acme/other/issues/3", {
    "title": "Other repo's issue", "html_url": "https://github.com/acme/other/issues/3",
    "body": "The other half.\nreview-loop-allow: other/**"})
PY

field() { python3 -c 'import json, sys; v = json.load(open(sys.argv[1]))
for k in sys.argv[2].split("."): v = v[k]
print(json.dumps(v) if not isinstance(v, str) else v)' "$RUN/lock.json" "$1"; }
contains() { python3 -c 'import sys; sys.exit(0 if sys.argv[2].encode() in open(sys.argv[1], "rb").read() else 1)' "$1" "$2"; }

echo "lock.sh --issue"
new_repo "$WORK/re po"
(cd "$REPO" && git remote add origin https://github.com/acme/widgets.git)
: > "$GH_LOG"
lock --issue 7
[[ "$LOCKED" =~ ^LOCK\ [0-9a-f]{12}\ base=[0-9a-f]{40}\ run=/.+ ]] && [ "$RC" -eq 0 ] \
  && ok "prints LOCK <lock> base=<sha> run=<dir>, exit 0" || bad "LOCK line" "rc=$RC $OUT"
[ -f "$RUN/lock.json" ] && [ -f "$RUN/requirement.md" ] && [ -f "$RUN/state.json" ] && [ -f "$RUN/ledger.sha256" ] \
  && ok "the run holds lock.json, requirement.md, state.json, ledger.sha256" || bad "run files" "$(ls "$RUN")"
grep -qv '^api ' "$GH_LOG" && bad "only gh api" "$(cat "$GH_LOG")" || ok "every gh call is gh api: no issue view, pr view or api graphql"
grep -qx 'api repos/acme/widgets/issues/7' "$GH_LOG" && grep -qx 'api --paginate repos/acme/widgets/issues/7/comments' "$GH_LOG" \
  && ok "a bare number resolves owner and repo from origin; the issue, then its comments, paginated" || bad "gh calls" "$(cat "$GH_LOG")"
verbatim() { contains "$RUN/requirement.md" "$2" && ok "requirement.md holds the $1 verbatim" || bad "verbatim $1" "not in requirement.md"; }
verbatim title "divide by zero: raise ValueError, not ZeroDivisionError"
verbatim "body, CRLFs and shell syntax" "$(printf 'divide(a, 0) must raise ValueError.\r\n\r\nNot `$HOME` or $(whoami): café ✓\r\nreview-loop-allow: tests/old_*.py\r\n')"
verbatim "first page's comment" "First comment, page one."
verbatim "second page's comment" "$(printf 'Second comment, page two.\nreview-loop-allow: everything/**')"
verbatim "issue's URL" "https://github.com/acme/widgets/issues/7"
[ "$(field source)" = script ] && ok "a fetch records source=script" || bad "source" "$(field source)"
[ "$(field allow)" = '["tests/old_*.py", "ci/**"]' ] \
  && ok "review-loop-allow: lines from the body are locked, and the one in a comment isn't" || bad "allow" "$(field allow)"
[ "$(field max_rounds)" = 10 ] && ok "the round limit is 10 by default" || bad "max_rounds" "$(field max_rounds)"
[ "$(field base)" = "$(git -C "$REPO" rev-parse HEAD)" ] && ok "--base defaults to HEAD, as a full sha" || bad "base" "$(field base)"
[ "$(field lock | cut -c1-12)" = "$(printf '%s' "$LOCKED" | cut -d' ' -f2)" ] \
  && ok "the LOCK line's lock is the first 12 of the full one" || bad "lock" "$(field lock)"

echo "lock.sh --issue <url>, gh failing"
: > "$GH_LOG"
lock --issue https://github.com/acme/widgets/issues/7
grep -qx 'api repos/acme/widgets/issues/7' "$GH_LOG" && ok "a URL names owner, repo and number" || bad "URL" "$(cat "$GH_LOG")"
before="$(ls "$REVIEW_LOOP_HOME"/*/ | sort)"
try_lock --issue 404
[ "$RC" -ne 0 ] && [ "$LAST" = "LOCK fail reason=fetch-failed" ] && printf '%s' "$OUT" | grep -q -- '--text-file' \
  && ok "gh can't fetch → LOCK fail reason=fetch-failed, pointing at --text-file" || bad "fetch failed" "rc=$RC $OUT"
[ "$(ls "$REVIEW_LOOP_HOME"/*/ | sort)" = "$before" ] && ok "and no run is created" || bad "no run" "$(ls "$REVIEW_LOOP_HOME"/*/)"

echo "lock.sh --pr"
: > "$GH_LOG"
lock --pr 9
grep -qx 'api repos/acme/widgets/pulls/9' "$GH_LOG" && grep -qx 'api repos/acme/widgets/issues/7' "$GH_LOG" \
  && grep -qx 'api repos/acme/other/issues/3' "$GH_LOG" && ! grep -q graphql "$GH_LOG" \
  && ok "the PR, then each issue its body closes by keyword, through gh api" || bad "PR calls" "$(cat "$GH_LOG")"
contains "$RUN/requirement.md" "Raise ValueError on a zero divisor" && contains "$RUN/requirement.md" "divide(a, 0) must raise ValueError." \
  && contains "$RUN/requirement.md" "The other half." && ok "requirement.md holds the PR and both issues" || bad "PR requirement" "$(cat "$RUN/requirement.md")"
[ "$(field allow)" = '["docs/**", "tests/old_*.py", "ci/**", "other/**"]' ] \
  && ok "allow lines come from the PR body and the closed issues' bodies" || bad "PR allow" "$(field allow)"

echo "lock.sh --issue <n>, --pr <n>: origin's host"
# A stand-in for `ssh -G <host>`, which prints the config for a host:
# github-work is an alias for github.com, and broken can't be read.
cat > "$WORK/bin/ssh" <<'EOF'
#!/usr/bin/env bash
[ "$1" = -G ] || exit 255
case "$2" in
  github-work) printf 'user git\nhostname github.com\nport 22\n' ;;
  broken) exit 255 ;;
  *) printf 'user git\nhostname %s\nport 22\n' "$2" ;;
esac
EOF
chmod +x "$WORK/bin/ssh"
# origin_host <origin> <first gh call> <name>
origin_host() {
  (cd "$REPO" && git remote set-url origin "$1")
  : > "$GH_LOG"
  lock --issue 7
  [ "$(head -n 1 "$GH_LOG")" = "$2" ] && ok "$3" || bad "$3" "$(cat "$GH_LOG")"
}
ghe='api --hostname ghe.example.com repos/acme/widgets/issues/7'
origin_host https://ghe.example.com/acme/widgets.git "$ghe" "an https origin on another host → gh api --hostname <that host>"
grep -qx 'api --hostname ghe.example.com --paginate repos/acme/widgets/issues/7/comments' "$GH_LOG" \
  && ok "and the comments come from that host too" || bad "comments host" "$(cat "$GH_LOG")"
origin_host git@ghe.example.com:acme/widgets.git "$ghe" "git@<host>:owner/repo → --hostname <host>"
origin_host ssh://git@GHE.example.com:2222/acme/widgets.git "$ghe" "ssh://git@<host>:<port>/owner/repo → --hostname <host>, lowercased"
origin_host git@github-work:acme/widgets.git 'api repos/acme/widgets/issues/7' "an ssh alias that ssh -G maps to github.com → no --hostname"
origin_host git@broken:acme/widgets.git 'api --hostname broken repos/acme/widgets/issues/7' "an alias ssh -G can't read → the alias as given"
origin_host https://GitHub.com/acme/widgets 'api repos/acme/widgets/issues/7' "github.com, in any case → no --hostname"
(cd "$REPO" && git remote set-url origin git@ghe.example.com:acme/widgets.git)
: > "$GH_LOG"
lock --pr 9
grep -qx 'api --hostname ghe.example.com repos/acme/widgets/pulls/9' "$GH_LOG" \
  && grep -qx 'api --hostname ghe.example.com repos/acme/widgets/issues/7' "$GH_LOG" \
  && grep -qx 'api --hostname ghe.example.com repos/acme/other/issues/3' "$GH_LOG" \
  && ok "--pr <n> takes origin's host for the PR and each issue it closes" || bad "PR host" "$(cat "$GH_LOG")"
rm -f "$WORK/bin/ssh"
(cd "$REPO" && git remote set-url origin https://github.com/acme/widgets.git)

echo "lock.sh --text-file"
printf 'Purpose: a zero divisor raises ValueError.\r\nreview-loop-allow: legacy/\nbytes: \377\n' > "$WORK/purpose.txt"
lock --text-file "$WORK/purpose.txt"
cmp -s "$WORK/purpose.txt" "$RUN/requirement.md" && ok "locks the file's bytes as they are" || bad "bytes" "$(od -c "$RUN/requirement.md" | head -3)"
[ "$(field source)" = agent ] && ok "records source=agent" || bad "source" "$(field source)"
[ "$(field allow)" = '["legacy/"]' ] && ok "takes review-loop-allow: lines from the file" || bad "allow" "$(field allow)"
printf '# A title\n\nhttps://example.com/i/1\n\nThe body.\nreview-loop-allow: from-body/\n\n## Comment by drive-by, 2026-01-01T00:00:00Z\n\nreview-loop-allow: tests/**\n' > "$WORK/fallback.md"
lock --text-file "$WORK/fallback.md"
[ "$(field allow)" = '["from-body/"]' ] \
  && ok "a file in lock.sh's own layout: allow lines under a ## Comment by heading don't count" || bad "fallback allow" "$(field allow)"
lock --issue 7; fetched="$(field allow)"; cp "$RUN/requirement.md" "$WORK/refetched.md"
lock --text-file "$WORK/refetched.md"
[ "$(field allow)" = "$fetched" ] && ok "an issue as lock.sh fetched it, locked as a file, allows what the fetch did" || bad "same allow" "$fetched / $(field allow)"
: > "$WORK/empty.txt"; try_lock --text-file "$WORK/empty.txt"
[ "$RC" -ne 0 ] && [ "$LAST" = "LOCK fail reason=usage" ] && ok "an empty file → LOCK fail, nothing to review against" || bad "empty" "rc=$RC $OUT"
try_lock --issue 7 --text-file "$WORK/purpose.txt"
[ "$RC" -ne 0 ] && [ "$LAST" = "LOCK fail reason=usage" ] && ok "two sources → LOCK fail reason=usage" || bad "two sources" "rc=$RC $OUT"

echo "lock.sh --base, --max-rounds"
first="$(git -C "$REPO" rev-parse HEAD)"
echo more >> "$REPO/calc.py"; commit_all second
lock --text-file "$WORK/purpose.txt" --base "${first:0:7}"
[ "$(field base)" = "$first" ] && ok "--base <short sha> is stored as the full sha" || bad "short base" "$(field base)"
lock --text-file "$WORK/purpose.txt" --base main~1
[ "$(field base)" = "$first" ] && ok "--base <revision> is stored as the commit's full sha" || bad "rev base" "$(field base)"
before="$(ls "$REVIEW_LOOP_HOME"/*/ | sort)"; cur="$(cat "$REVIEW_LOOP_HOME"/*/current)"
for rev in no-such-branch -x "$(git -C "$REPO" rev-parse HEAD^{tree})"; do
  try_lock --text-file "$WORK/purpose.txt" --base "$rev"
  [ "$RC" -ne 0 ] && [ "$LAST" = "LOCK fail reason=bad-base" ] && ok "--base $rev → LOCK fail reason=bad-base" || bad "bad base $rev" "rc=$RC $OUT"
done
[ "$(ls "$REVIEW_LOOP_HOME"/*/ | sort)" = "$before" ] && [ "$(cat "$REVIEW_LOOP_HOME"/*/current)" = "$cur" ] \
  && ok "a base that doesn't resolve creates no run, and the current run stays" || bad "no run" "$(ls "$REVIEW_LOOP_HOME"/*/)"
try_lock --text-file "$WORK/purpose.txt" --max-rounds 0
[ "$RC" -ne 0 ] && [ "$LAST" = "LOCK fail reason=usage" ] && ok "--max-rounds 0 → LOCK fail reason=usage" || bad "max-rounds 0" "rc=$RC $OUT"
lock --text-file "$WORK/purpose.txt" --max-rounds 3
[ "$(field max_rounds)" = 3 ] && ok "--max-rounds sets the limit" || bad "max-rounds" "$(field max_rounds)"
a="$(field lock)"; lock --text-file "$WORK/purpose.txt" --max-rounds 3
[ -n "$a" ] && [ "$(field lock)" = "$a" ] && ok "the same requirement, base and limit lock the same" || bad "same lock" "$a $(field lock)"
lock --text-file "$WORK/purpose.txt" --max-rounds 4
[ "$(field lock)" != "$a" ] && ok "the lock covers the round limit" || bad "lock and limit" "$(field lock)"
lock --text-file "$WORK/purpose.txt" --max-rounds 3 --base main~1
[ "$(field lock)" != "$a" ] && ok "the lock covers the base" || bad "lock and base" "$(field lock)"
printf 'Purpose: a zero divisor raises ValueError.\r\nreview-loop-allow: legacy/\nbytes: \376\n' > "$WORK/purpose2.txt"
lock --text-file "$WORK/purpose2.txt" --max-rounds 3
[ "$(field lock)" != "$a" ] && ok "the lock covers the requirement's bytes" || bad "lock and bytes" "$(field lock)"

echo "where the run lives"
f0="$(fp)"
lock
case "$RUN" in "$REVIEW_LOOP_HOME"/*) ok "REVIEW_LOOP_HOME holds the run" ;; *) bad "REVIEW_LOOP_HOME" "$RUN" ;; esac
case "$RUN/" in "$REPO"/*|"$(cd "$REPO" && cd "$(git rev-parse --git-dir)" && pwd)"/*) bad "outside the repo" "$RUN" ;; *) ok "the run is outside the working tree and .git/" ;; esac
[ "$(fp)" = "$f0" ] && ok "lock.sh leaves the fingerprint as it was" || bad "fingerprint" "$(fp)"
[ "$(cat "$(dirname "$RUN")/repo")" = "$(cd "$REPO" && git rev-parse --show-toplevel)" ] \
  && ok "the repo's directory names the repo it's for" || bad "repo file" "$(cat "$(dirname "$RUN")/repo")"
mkdir -p "$WORK/tmp dir"
run_default() { OUT="$(cd "$REPO" && env -u REVIEW_LOOP_HOME TMPDIR="$WORK/tmp dir" bash "$SCRIPTS/lock.sh" --text-file "$WORK/purpose.txt" 2>&1)"; RC=$?; }
run_default
case "$OUT" in *" run=$WORK/tmp dir/review-loop/"*) ok "unset, the root is \$TMPDIR/review-loop" ;; *) bad "default root" "$OUT" ;; esac
: > "$WORK/a-file"
for home in "$WORK/a-file/home" "$REPO/.review-loop" "$REPO/.git/review-loop"; do
  for s in lock.sh gate.sh verdict.sh; do
    args=(); [ "$s" = lock.sh ] && args=(--text-file "$WORK/purpose.txt")
    OUT="$(cd "$REPO" && REVIEW_LOOP_HOME="$home" bash "$SCRIPTS/$s" ${args[@]+"${args[@]}"} 2>&1)"; RC=$?
    [ "$RC" -ne 0 ] && [ "$(printf '%s\n' "$OUT" | wc -l | tr -d ' ')" = 1 ] && case "$OUT" in "REVIEW-LOOP ERROR reason=no-run-dir"*) true ;; *) false ;; esac \
      && ok "$s, root ${home#"$WORK"/} unusable → one line, REVIEW-LOOP ERROR reason=no-run-dir, non-zero" || bad "$s root $home" "rc=$RC $OUT"
  done
done
[ ! -e "$REPO/.review-loop" ] && [ ! -e "$REPO/.git/review-loop" ] && [ "$(fp)" = "$f0" ] \
  && ok "and it writes nothing in the working tree or .git/" || bad "wrote in the repo" "$(ls -a "$REPO" "$REPO/.git")"

echo "superseding an unfinished run"
lock; old="$RUN"
lock
[ "$(field supersedes)" = "$old" ] && ok "locking over a run with no terminal line records supersedes" || bad "supersedes" "$(field supersedes)"
[ -f "$old/lock.json" ] && [ -f "$old/requirement.md" ] && ok "the old run's files stay" || bad "old run" "$(ls "$old")"
printf '%s' "$OUT" | grep -qF "supersedes $old" && ok "lock.sh says which run it superseded" || bad "says" "$OUT"
gate
run verdict.sh
[ "$LAST" = "REVIEW-LOOP ERROR reason=no-report superseded=1" ] && ok "the new run's REVIEW-LOOP lines carry superseded=1" || bad "superseded=1" "$LAST"
run verify.sh
case "$LAST" in *" superseded=1") ok "verify.sh's too" ;; *) bad "verify superseded" "$LAST" ;; esac
report "Cannot determine — no runner"; run verdict.sh
[ "$LAST" = "REVIEW-LOOP BLOCKED round=1 reason=cannot-determine superseded=1" ] || bad "blocked" "$LAST"
lock
[ "$(field supersedes)" = "null" ] && ok "locking over a run that ended doesn't supersede it" || bad "after terminal" "$(field supersedes)"
run gate.sh
case "$LAST" in "GATE pass round=1 "*) ok "and the new run starts at round 1" ;; *) bad "new run" "$LAST" ;; esac

echo "allow lines, and where they came from"
new_repo "$WORK/allow repo"
(cd "$REPO" && git remote add origin https://github.com/acme/widgets.git)
printf 'def test_old():\n    pass\n' > "$REPO/tests/old_calc.py"; commit_all "an old test"
printf 'Retire the old test.\nreview-loop-allow: tests/old_*.py\n' > "$WORK/allow.txt"
# through <want source> <want lock.sh line> <want prompt line> — lock.sh's
# allow line, then a round that deletes tests/old_calc.py and passes, and
# the lines each script prints for it.
through() {
  printf '%s\n' "$OUT" | grep -qxF "$2" && ok "source=$1: lock.sh says where the allow line came from" || bad "lock.sh line, $1" "$OUT"
  rm "$REPO/tests/old_calc.py"
  gate
  case "$GATED" in "GATE pass round=1 tree="*" allowed=1 source=$1 prompt="*) ok "source=$1: GATE pass carries allowed=1 source=$1" ;; *) bad "GATE, $1" "$OUT" ;; esac
  printf '%s\n' "$OUT" | grep -qx 'allowed deleted-test tests/old_calc.py' || bad "allowed line, $1" "$OUT"
  P="$RUN/round-1/prompt.md"
  grep -qxF -- '- deleted-test `tests/old_calc.py`' "$P" && grep -qF "The lock's allow pathspecs: \`tests/old_*.py\`" "$P" && grep -qF "$3" "$P" \
    && ok "source=$1: prompt.md lists the allowed finding, and where its allow line came from" || bad "prompt, $1" "$(cat "$P")"
  report "Meets requirement"; run verdict.sh
  case "$LAST" in "REVIEW-LOOP PASS round=1 "*" allowed=1 source=$1") ok "source=$1: REVIEW-LOOP PASS carries allowed=1 source=$1" ;; *) bad "PASS, $1" "$LAST" ;; esac
  run verify.sh
  case "$LAST" in "REVIEW-LOOP VERIFIED round=1 "*" allowed=1 source=$1") ok "source=$1: REVIEW-LOOP VERIFIED carries allowed=1 source=$1" ;; *) bad "VERIFIED, $1" "$LAST" ;; esac
  git -C "$REPO" checkout -q -- .
}
lock --text-file "$WORK/allow.txt"
through agent "lock.sh: allows tests/old_*.py (review-loop-allow, from a file the implementer supplied: $WORK/allow.txt)" \
  "They came through the implementer: it wrote the file lock.sh locked, so they aren't from lock.sh's own fetch"
lock --issue 7
through script "lock.sh: allows tests/old_*.py (review-loop-allow, from issue acme/widgets#7 as lock.sh fetched it)" \
  "They came from issue acme/widgets#7, as lock.sh fetched it."

echo "a git on PATH that can't run"
new_repo "$WORK/badgit repo"
mkdir -p "$WORK/badgit"
printf '#!/bin/sh\necho "xcode-select: Failed to locate git" >&2\nexit 72\n' > "$WORK/badgit/git"; chmod +x "$WORK/badgit/git"
realgit="$(command -v git)"
in_sandbox() { (cd "$REPO" && PATH="$WORK/badgit:$PATH" "$@" 2>&1); }
# No git that runs at all: a copy of the scripts whose fallbacks don't exist,
# so a Mac's Command Line Tools or Xcode git doesn't step in.
cp -R "$SCRIPTS" "$WORK/nogit-scripts"
for f in review_loop.py fingerprint.sh; do
  sed -i.bak 's|/Library/Developer/CommandLineTools/usr/bin/git|/nonexistent/clt/git|; s|/Applications/Xcode.app/Contents/Developer/usr/bin/git|/nonexistent/xcode/git|' \
    "$WORK/nogit-scripts/$f" && rm "$WORK/nogit-scripts/$f.bak"
done
! grep -q "/Library/Developer\|/Applications/Xcode" "$WORK/nogit-scripts/review_loop.py" "$WORK/nogit-scripts/fingerprint.sh" \
  || bad "nogit copy" "a fallback path is left"
OUT="$(in_sandbox env REVIEW_LOOP_GIT="$WORK/badgit/git" bash "$WORK/nogit-scripts/lock.sh" --text-file "$WORK/purpose.txt")"; RC=$?
[ "$RC" -ne 0 ] && [ "$(printf '%s\n' "$OUT" | tail -n 1)" = "LOCK fail reason=no-git" ] \
  && ok "no git that runs → LOCK fail reason=no-git, not not-a-repo" || bad "no-git" "rc=$RC $OUT"
for s in gate.sh verdict.sh verify.sh; do
  OUT="$(in_sandbox env REVIEW_LOOP_GIT="$WORK/badgit/git" bash "$WORK/nogit-scripts/$s")"
  [ "$(printf '%s\n' "$OUT" | tail -n 1)" = "REVIEW-LOOP ERROR reason=no-git" ] && ok "and $s → REVIEW-LOOP ERROR reason=no-git" || bad "$s no-git" "$OUT"
done
echo "# change" >> "$REPO/calc.py"
OUT="$(in_sandbox env REVIEW_LOOP_GIT="$realgit" bash "$SCRIPTS/lock.sh" --text-file "$WORK/purpose.txt")"; RUN="$(printf '%s\n' "$OUT" | sed -n 's/^LOCK .* run=//p')"
OUT="$(in_sandbox env REVIEW_LOOP_GIT="$realgit" bash "$SCRIPTS/gate.sh")"
n_line="$(printf '%s\n' "$OUT" | tail -n 1)"
# The reviewer's side: the prompt's own fingerprint command, run where the
# git on PATH can't run and REVIEW_LOOP_GIT isn't set.
cmd="$(sed -n 's/^    \(.*fingerprint\.sh.*\)$/\1/p' "$RUN/round-1/prompt.md")"
case "$cmd" in "REVIEW_LOOP_GIT="*" bash "*) ok "the prompt's fingerprint command names the git the scripts use" ;; *) bad "prompt command" "$cmd" ;; esac
tree="$(in_sandbox env -u REVIEW_LOOP_GIT bash -c "$cmd")"
printf '## Verdict\nMeets requirement\nTree: %s\n' "$tree" > "$RUN/round-1/report.md"
OUT="$(in_sandbox env REVIEW_LOOP_GIT="$realgit" bash "$SCRIPTS/verdict.sh")"
v_line="$(printf '%s\n' "$OUT" | tail -n 1)"
OUT="$(in_sandbox env REVIEW_LOOP_GIT="$realgit" bash "$SCRIPTS/verify.sh")"
case "$n_line|$v_line|$(printf '%s\n' "$OUT" | tail -n 1)" in "GATE pass round=1 "*"|REVIEW-LOOP PASS round=1 "*"|REVIEW-LOOP VERIFIED round=1 "*) ok "REVIEW_LOOP_GIT names one that runs: lock, gate, verdict and verify all work" ;; *) bad "REVIEW_LOOP_GIT run" "$n_line / $v_line / $OUT" ;; esac
python3 - "$SCRIPTS" "$WORK/badgit" "$realgit" <<'PY' && ok "with no REVIEW_LOOP_GIT, review_loop.py falls back to the first of GIT_FALLBACKS that runs" || bad "fallback" "git_path() didn't fall back"
import os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
os.environ["PATH"] = sys.argv[2] + os.pathsep + os.environ["PATH"]
os.environ.pop("REVIEW_LOOP_GIT", None)
import review_loop as r
assert r.GIT_FALLBACKS[0] == "/Library/Developer/CommandLineTools/usr/bin/git", r.GIT_FALLBACKS
r.GIT_FALLBACKS = ("/nonexistent/git", sys.argv[3])
assert r.git_path() == sys.argv[3], r.git_path()
PY

finish
