#!/usr/bin/env bash
# Tests for skills/review-loop/scripts/verify.sh --report: the end report,
# printed from the run's files with no model in the path. Every heading, in
# order, `none` under an empty section, verify.sh's own last line and exit
# status; the last round's VERDICT, FINDING, MISSING and RUN lines, from
# its report block; the Reviewer line, same-vendor, cross-vendor, not known
# or not recorded, from the reviewer's and the implementer's harness; the
# Suggested /goal line, filled in from the lock; each thing the gate let through, under Relaxed and only there,
# naming only the include allow lines that cover it as the ones it passed
# on, never an exclude line, or, when every allow line is an exclude,
# saying the path is outside them;
# source=agent under "Not shown by this record"; a run that stopped, blocked
# or never finished, and why; STALE and TAMPERED; every round in order,
# failed gates included; the changed files as git shows them; no file
# changed by reporting, a stat-dirty index included; every line within 100
# columns, but a status line or a command; no run; a run recorded before
# the report, its failed gates not recorded; the checks, and what they
# wrote and removed; a --base-file lock's commit, and a shallow clone's
# reason for naming none; the scripts' ids, `called` in the record, and a
# round run from changed scripts; and the gate.sh --check command it
# prints, run as printed. Offline, in throwaway repos.
#
#   bash skills/review-loop/tests/report.test.sh
set -uo pipefail
. "$(dirname "$0")/helpers.sh"

unset REVIEW_LOOP_CALLED GH_TOKEN GITHUB_TOKEN GH_ENTERPRISE_TOKEN GITHUB_ENTERPRISE_TOKEN REVIEW_LOOP_GITHUB_API \
  http_proxy HTTP_PROXY https_proxy HTTPS_PROXY all_proxy ALL_PROXY
export no_proxy=127.0.0.1,localhost NO_PROXY=127.0.0.1,localhost
export TMPDIR="$WORK/tmp dir"
mkdir -p "$TMPDIR"

HEADINGS="Outcome|Requirement|Base and tree|Scripts|Rounds|Last review|Reviewer|Relaxed|Flagged for the reviewer|Checks|Not shown by this record|Changed files|Re-check|Suggested /goal"
# Both the implementer's scripts and the reviewer's report.sh read the
# harness from the environment: Claude Code's, unless a test says otherwise.
export CLAUDECODE=1
unset CODEX_THREAD_ID CODEX_SESSION_ID HERDR_ENV
# section <name> — the lines under heading <name> in $OUT, up to the blank
# line that ends it.
section() { printf '%s\n' "$OUT" | awk -v h="== $1 ==" '$0 == h { on = 1; next } on && $0 == "" { exit } on { print }'; }
# has_line <section> <line> — the section holds that line, exactly.
has_line() { section "$1" | grep -qxF -- "$2"; }
# sections_with <text> — the headings of the sections with a line holding
# <text>, one name a line.
sections_with() { printf '%s\n' "$OUT" | awk -v t="$1" '/^== .* ==$/ { h = substr($0, 4, length($0) - 6); next } index($0, t) { print h }' | sort -u; }
# says <section> <sentence> — the section says it, however its lines wrap.
says() { section "$1" | sed 's/^ *//' | paste -sd ' ' - | grep -qF -- "$2"; }
# headings — the heading lines of $OUT, one name a line, in order.
headings() { printf '%s\n' "$OUT" | sed -n 's/^== \(.*\) ==$/\1/p' | paste -sd '|' -; }
json_at() { python3 -c 'import json, sys; v = json.load(open(sys.argv[1], encoding="utf-8"))
for k in sys.argv[2].split("."): v = v[int(k)] if isinstance(v, list) else v[k]
print(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, sort_keys=True))' "$1" "$2"; }
# wide — the lines of $OUT wider than 100 columns that the report built
# itself: all but a status line or a command it prints whole, one a line,
# and a path that's wider on its own.
wide() {
  printf '%s\n' "$OUT" | python3 -c 'import sys
for l in sys.stdin.read().split("\n"):
    t = l.strip()
    if len(l) > 100 and not t.startswith(("REVIEW-LOOP ", "GATE ", "bash ", "git log -1 ", "/goal ")):
        print(l)'
}
# rep — verify.sh --report. Sets OUT, RC and LAST, as run does, and keeps
# every line any report prints wider than 100 columns in WIDE.
WIDE=
rep() { run verify.sh --report; WIDE="$WIDE$(wide)"; }
# joined <section> — the section's lines, each without its indent, joined
# by a space: what it says, however it wraps.
joined() { section "$1" | sed 's/^ *//' | paste -sd ' ' -; }
# plain — verify.sh, no flag: its last line.
plain() { (cd "$REPO" && bash "$SCRIPTS/verify.sh" 2>&1) | tail -n 1; }
# snapshot — every file in the run, the repo's working tree and .git, with
# its sha256 and mtime.
snapshot() {
  python3 - "$RUN" "$REPO" <<'PY'
import hashlib, os, sys
for top in sys.argv[1:]:
    for d, _, files in sorted(os.walk(top)):
        for f in sorted(files):
            p = os.path.join(d, f)
            print(p, os.stat(p).st_mtime_ns, hashlib.sha256(open(p, "rb").read()).hexdigest())
PY
}
put_checks() { mkdir -p "$REPO/.agents/review-loop"; printf '%b' "$1" > "$REPO/.agents/review-loop/checks.txt"; commit_all "checks"; }
# passed <name> [lock args…] — a new repo and run whose round 1 passed.
passed() {
  local name="$1"; shift
  new_repo "$WORK/$name"; lock "$@"
  echo "# change" >> "$REPO/calc.py"; printf 'x\n' > "$REPO/new file é.py"
  gate; report "Meets requirement"; run verdict.sh
}
id_of() { local v; v="$(bash "$1/gate.sh" --version)"; printf '%s\n' "${v#review-loop scripts }"; }
ID="$(id_of "$SCRIPTS")"

echo "SKILL.md"
for form in '${CLAUDE_SKILL_DIR}/scripts/verify.sh" --report' '$HOME/.agents/skills/review-loop/scripts/verify.sh" --report'; do
  grep -qF "$form" "$SKILL_DIR/SKILL.md" && ok "SKILL.md runs ${form%\"*} --report" || bad "SKILL.md runs $form" "not found"
done

echo "after a clean pass"
passed "clean repo"
TREE="$(fp)"; before="$(snapshot)"
rep
[ "$(headings)" = "$HEADINGS" ] && ok "every heading, once each, in order" || bad "headings" "$(headings)"
empty=; IFS='|' read -r -a names <<<"$HEADINGS"
for h in "${names[@]}"; do [ -n "$(section "$h")" ] || empty="$empty [$h]"; done
[ -z "$empty" ] && ok "no section is left empty" || bad "empty sections" "$empty"
[ "$(section Relaxed)" = none ] && ok "none under Relaxed" || bad "Relaxed" "$(section Relaxed)"
[ "$(section "Flagged for the reviewer")" = none ] && ok "none under Flagged for the reviewer" || bad "Flagged" "$(section "Flagged for the reviewer")"
[ "$(section Checks)" = "none configured" ] && ok "Checks, with no list: none configured" || bad "Checks" "$(section Checks)"
[ "$RC" -eq 0 ] && [ "$LAST" = "$(plain)" ] && case "$LAST" in "REVIEW-LOOP VERIFIED round=1 tree=${TREE:0:12} "*) true ;; *) false ;; esac \
  && ok "it ends with verify.sh's own line, REVIEW-LOOP VERIFIED …, exit 0" || bad "last line" "rc=$RC $LAST"
has_line Outcome "Last status line:" && has_line Outcome "  $(json_at "$RUN/state.json" terminal)" \
  && has_line Outcome "verify.sh now: VERIFIED, as the last line says" \
  && ok "Outcome: the run's last status line, and what verify.sh says now" || bad "Outcome" "$(section Outcome)"
has_line "Base and tree" "Base: $(git -C "$REPO" rev-parse HEAD) $(git -C "$REPO" log -1 --format='%aI %an %s')" \
  && has_line "Base and tree" "Reviewed tree: $TREE, round 1's" && has_line "Base and tree" "Tree now: $TREE, the reviewed tree" \
  && ok "Base and tree: the locked base, the reviewed tree, and the tree now, the same" || bad "Base and tree" "$(section "Base and tree")"
[ "$(section Rounds)" = "round 1: gate pass (allowed 0); verdict Meets requirement, PASS; tree ${TREE:0:12}" ] \
  && ok "Rounds: one line for the one round" || bad "Rounds" "$(section Rounds)"
! printf '%s' "$OUT" | grep -q "$(printf '\033')" && ok "plain text: no colour codes" || bad "colour" "$OUT"
[ "$(snapshot)" = "$before" ] && ok "reporting changed no file in the run, the working tree or .git/" \
  || bad "changed" "$(diff <(echo "$before") <(snapshot))"

echo "changed files"
printf 'y\n' > "$REPO/another.py"; printf 'gone\n' > "$REPO/calc.py"; git -C "$REPO" rm -q tests/test_calc.py
rep
base="$(json_at "$RUN/lock.json" base)"
want="$(printf 'git diff --stat %s:\n%s\nUntracked:\n%s' "$base" "$(git -C "$REPO" diff --stat "$base")" \
  "$(git -C "$REPO" ls-files --others --exclude-standard | sed 's/^/  /')")"
[ "$(section "Changed files")" = "$want" ] \
  && ok "Changed files: git diff --stat <base> and the untracked files, as they are when it runs" || bad "changed files" "$(section "Changed files") / want $want"
[ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP STALE round=1" ] && [ "$LAST" = "$(plain)" ] \
  && ok "an edit since the pass: it ends with REVIEW-LOOP STALE round=1, non-zero" || bad "stale" "rc=$RC $LAST"
has_line "Base and tree" "Reviewed tree: $TREE, round 1's" && has_line "Base and tree" "Tree now: $(fp), not the reviewed tree" \
  && [ "$(fp)" != "$TREE" ] && ok "Base and tree: the reviewed tree and the tree now, different" || bad "trees" "$(section "Base and tree")"
rm "$REPO/another.py"
git -C "$REPO" reset -q; git -C "$REPO" checkout -q -- calc.py tests
OUT_CLEAN="$(cd "$REPO" && git diff --stat "$base")"
rep
[ -z "$OUT_CLEAN" ] && [ "$(section "Changed files")" = "$(printf 'git diff --stat %s:\n  no change\nUntracked:\n  "new file \\303\\251.py"' "$base")" ] \
  && ok "nothing tracked changed: no change, and the untracked file as git names it" || bad "no change" "$(section "Changed files")"

echo "tampered"
passed "tamper repo"
printf ' ' >> "$RUN/round-1/report.md"
rep
[ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP TAMPERED $RUN/round-1/report.md" ] && [ "$(headings)" = "$HEADINGS" ] \
  && ok "an edited record file: every heading still, and REVIEW-LOOP TAMPERED <path> last, non-zero" || bad "tampered" "rc=$RC $OUT"
printf '{broken' > "$RUN/state.json"
rep
[ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP TAMPERED $RUN/state.json" ] && [ "$(headings)" = "$HEADINGS" ] \
  && has_line Outcome "state.json is unreadable, so where the run stands isn't known." \
  && ok "an unreadable state.json: it still reports, says so, and ends TAMPERED state.json" || bad "broken state" "rc=$RC $OUT"
passed "no round repo"
TREE="$(fp)"
set_state 'del st["round"]'
rep
[ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP TAMPERED $RUN/state.json" ] && [ "$(headings)" = "$HEADINGS" ] \
  && ! printf '%s\n' "$OUT" | grep -q Traceback \
  && [ "$(joined Rounds)" = "round 1: gate pass (allowed 0); verdict Meets requirement, PASS; tree ${TREE:0:12}" ] \
  && joined Outcome | grep -qF "state.json isn't in the shape the scripts read (bad or missing: round)" \
  && has_line Outcome "Passed at round not recorded." \
  && ok "a state.json missing round: every heading, its rounds still, not recorded for the round, and TAMPERED state.json last" \
  || bad "no round" "rc=$RC $OUT"

echo "relaxed"
# relaxed_is <what> <lines> — Relaxed holds exactly these lines.
relaxed_is() {
  [ "$(section Relaxed)" = "$2" ] && ok "$1, under Relaxed and nothing else there" || bad "relaxed: $1" "$(section Relaxed)"
}
new_repo "$WORK/allow repo"
printf 'Retire the divide test.\nreview-loop-allow: tests/test_calc.py\n' > "$WORK/allow.txt"
lock --text-file "$WORK/allow.txt"
rm "$REPO/tests/test_calc.py"; echo "# change" >> "$REPO/calc.py"
gate; report "Meets requirement"; run verdict.sh; rep
[ "$(joined Relaxed)" = "allowed deleted-test tests/test_calc.py, round 1 on review-loop-allow: tests/test_calc.py, from a file the implementer supplied: $WORK/allow.txt" ] \
  && [ "$(section Relaxed | head -n 1)" = "allowed deleted-test tests/test_calc.py, round 1" ] \
  && ok "an allowed finding, with the allow line that covered it and where that came from, under Relaxed and nothing else there" \
  || bad "relaxed: allowed" "$(section Relaxed)"
[ "$(joined Rounds)" = "round 1: gate pass (allowed 1): allowed deleted-test tests/test_calc.py; verdict Meets requirement, PASS; tree $(fp | cut -c1-12)" ] \
  && ok "and Rounds lists it on its round's line" || bad "allowed in Rounds" "$(section Rounds)"
[ "$(sections_with "allowed deleted-test")" = "$(printf 'Relaxed\nRounds')" ] \
  && ok "and no other section calls it allowed" || bad "allowed elsewhere" "$(sections_with "allowed deleted-test")"
case "$LAST" in "REVIEW-LOOP VERIFIED round=1 "*" allowed=1 source=agent") ok "VERIFIED, allowed=1" ;; *) bad "allowed verified" "$LAST" ;; esac

# An exclude allow line narrows what the include lines cover; it covers
# nothing itself, so Relaxed names only the include line.
new_repo "$WORK/exclude repo"
printf 'def test_keep():\n    pass\n' > "$REPO/tests/test_keep.py"; printf 'def test_other():\n    pass\n' > "$REPO/tests/test_other.py"
commit_all "more tests"
printf 'Retire the other test.\nreview-loop-allow: tests/**\nreview-loop-allow: :!tests/test_keep.py\n' > "$WORK/exclude.txt"
lock --text-file "$WORK/exclude.txt"
rm "$REPO/tests/test_other.py"; echo "# change" >> "$REPO/calc.py"
gate; report "Meets requirement"; run verdict.sh; rep
[ "$(section Relaxed | grep -c 'on review-loop-allow:')" -eq 1 ] \
  && [ "$(joined Relaxed)" = "allowed deleted-test tests/test_other.py, round 1 on review-loop-allow: tests/**, from a file the implementer supplied: $WORK/exclude.txt" ] \
  && ! joined Relaxed | grep -qF ':!tests/test_keep.py' \
  && ok "an include and an exclude allow line: Relaxed names the include line alone" || bad "relaxed: exclude" "$(section Relaxed)"

# Every allow line an exclude: git reads them as every path but theirs, and
# Relaxed says that, not that none matches.
for ex in ':!calc.py' ':^calc.py' ':(exclude)calc.py' ':(exclude,glob)calc.py'; do
  new_repo "$WORK/only exclude repo $ex"
  printf 'Retire the divide test.\nreview-loop-allow: %s\n' "$ex" > "$WORK/only-exclude.txt"
  lock --text-file "$WORK/only-exclude.txt"
  rm "$REPO/tests/test_calc.py"; echo "# change" >> "$REPO/calc.py"
  gate; report "Meets requirement"; run verdict.sh; rep
  [ "$(joined Relaxed)" = "allowed deleted-test tests/test_calc.py, round 1 because every review-loop-allow line is an exclude, which git reads as every path but those they name, and tests/test_calc.py is outside them: excluding review-loop-allow: $ex, from a file the implementer supplied: $WORK/only-exclude.txt" ] \
    && ! section Relaxed | grep -q 'on review-loop-allow:\|none matches' \
    && ok "only an exclude allow line, $ex: Relaxed says the path is outside it" || bad "relaxed: only $ex" "$(section Relaxed)"
done

passed "limit repo" --text-file "$WORK/req.txt" --max-rounds 5; rep
relaxed_is "a round limit other than the default" "round limit 5, not the default 10"

new_repo "$WORK/supersede repo"; lock
old="$RUN"; echo "# change" >> "$REPO/calc.py"; gate
lock; gate; report "Meets requirement"; run verdict.sh; rep
relaxed_is "a run that superseded an unfinished one, and which" \
  "$(printf 'superseded: this run took over from one that never reached a terminal line:\n  %s' "$old")"
case "$LAST" in "REVIEW-LOOP VERIFIED "*" superseded=1") ok "and its last line says superseded=1" ;; *) bad "superseded line" "$LAST" ;; esac

# A stub API, so lock.sh fetches over HTTPS from a base that isn't the host's.
cat > "$WORK/stub.py" <<'PY'
import json, os, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
ISSUE = {"title": "Zero divisor", "html_url": "https://github.com/acme/widgets/issues/7",
         "body": "divide(a, 0) must raise ValueError.\n"}
class Stub(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass
    def do_GET(self):
        path = self.path.split("?")[0]
        value = {"/repos/acme/widgets/issues/7": ISSUE, "/repos/acme/widgets/issues/7/comments": []}.get(path)
        body = json.dumps(value).encode()
        self.send_response(200 if value is not None else 404)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
srv = HTTPServer(("127.0.0.1", 0), Stub)
open(sys.argv[1] + ".tmp", "w").write(str(srv.server_address[1]))
os.replace(sys.argv[1] + ".tmp", sys.argv[1])
srv.serve_forever()
PY
python3 "$WORK/stub.py" "$WORK/stub.port" & BG_PIDS="$BG_PIDS $!"
i=0; while [ ! -s "$WORK/stub.port" ] && [ "$i" -lt 100 ]; do sleep 0.1; i=$((i + 1)); done
API="http://127.0.0.1:$(cat "$WORK/stub.port")"
mkdir -p "$WORK/failgh"; printf '#!/bin/sh\necho "gh: not signed in" >&2\nexit 1\n' > "$WORK/failgh/gh"; chmod +x "$WORK/failgh/gh"
new_repo "$WORK/api repo"; (cd "$REPO" && git remote add origin https://github.com/acme/widgets.git)
PATH="$WORK/failgh:$PATH" REVIEW_LOOP_GITHUB_API="$API" lock --issue 7
echo "# change" >> "$REPO/calc.py"; gate; report "Meets requirement"; run verdict.sh; rep
relaxed_is "a fetch from somewhere other than the host's usual API" \
  "$(printf 'API: the requirement was fetched from %s,\n  not the host'"'"'s usual API, https://api.github.com' "$API")"
has_line Requirement "Fetched: via https, from $API" && has_line Requirement "From: https://github.com/acme/widgets/issues/7 (issue acme/widgets#7)" \
  && ok "and Requirement says how it was fetched, and from where" || bad "fetched" "$(section Requirement)"

new_repo "$WORK/gone repo"; lock
python3 - "$REPO/tests/test_calc.py" <<'PY'
import sys
p = sys.argv[1]
s = open(p).read()
assert "def test_divides(" in s
open(p, "w").write(s.replace("def test_divides(", "def test_divides_again("))
PY
gate; report "Meets requirement"; run verdict.sh; rep
[ "$(section "Flagged for the reviewer")" = "$(printf "From round 1's gate:\ngone-test test_divides, in tests/test_calc.py")" ] \
  && ok "a test at the base and gone now, under Flagged for the reviewer" || bad "gone" "$(section "Flagged for the reviewer")"
[ "$(section Relaxed)" = none ] && ok "and not under Relaxed: the gate didn't let it through, it flagged it" || bad "gone relaxed" "$(section Relaxed)"

echo "where the requirement came from"
# not_shown_agent — Not shown by this record has the source=agent limit.
not_shown_agent() { says "Not shown by this record" "- source=agent: the requirement and its allow lines reached the lock through the implementer."; }
passed "agent repo"; rep
not_shown_agent && has_line Requirement "Source: agent: a text file the implementer supplied" \
  && ok "a --text-file lock: source=agent, and its limit under Not shown by this record" || bad "agent" "$OUT"
# The report's line: written through report.sh, which either party can
# run. The old line, that the implementer saved it, is gone.
says "Not shown by this record" "- The reviewer's report is written through report.sh, a script either the reviewer or the implementer can run" \
  && ! printf '%s\n' "$OUT" | sed 's/^ *//' | paste -sd ' ' - | grep -qF "saved it whenever the subagent couldn't" \
  && says "Not shown by this record" "- No check list: nothing but the reviewer ran the project's tests." \
  && says "Not shown by this record" "- The scripts were run by the implementer. Nothing made it run them." \
  && ok "and the limits that apply to every run like it: the report through report.sh, either party's to run, no check list, the scripts run by the implementer" \
  || bad "not shown" "$(section "Not shown by this record")"
new_repo "$WORK/script repo"; (cd "$REPO" && git remote add origin https://github.com/acme/widgets.git)
python3 - "$GH_FIXTURES" <<'PY'
import json, os, sys
d = sys.argv[1]
open(os.path.join(d, "repos_acme_widgets_issues_7.json"), "w").write(json.dumps(
    {"title": "Zero divisor", "html_url": "https://github.com/acme/widgets/issues/7", "body": "divide(a, 0) must raise ValueError.\n"}))
open(os.path.join(d, "repos_acme_widgets_issues_7_comments.json"), "w").write("[]")
PY
lock --issue 7; echo "# change" >> "$REPO/calc.py"; gate; report "Meets requirement"; run verdict.sh; rep
has_line "Suggested /goal" "/goal Use review-loop for https://github.com/acme/widgets/issues/7. Done when the last review-loop status" \
  && ok "Suggested /goal, from an issue lock: the issue's URL" || bad "goal issue" "$(section "Suggested /goal")"
! not_shown_agent && has_line Requirement "Source: script: lock.sh fetched it itself" && has_line Requirement "Fetched: via gh, from https://api.github.com" \
  && [ "$(section Relaxed)" = none ] && ok "a script-fetched lock: no source=agent limit, and the host's usual API isn't relaxed" || bad "script" "$OUT"

echo "a --base-file lock"
new_repo "$WORK/base repo"
mkdir -p "$REPO/docs"; printf '# Zero divisor\n\ndivide(a, 0) must raise ValueError.\n' > "$REPO/docs/task.md"
(cd "$REPO" && git add -A && GIT_AUTHOR_NAME="Ann Author" GIT_AUTHOR_EMAIL=ann@example.com \
  GIT_AUTHOR_DATE=2026-01-02T03:04:05+00:00 git commit -qm "Write the requirement")
wrote="$(git -C "$REPO" rev-parse HEAD)"
echo "# later" >> "$REPO/calc.py"; commit_all "a later commit"
BASE="$(git -C "$REPO" rev-parse HEAD)"; BLOB="$(git -C "$REPO" rev-parse HEAD:docs/task.md)"
lock --base-file docs/task.md
echo "# change" >> "$REPO/calc.py"; gate; report "Meets requirement"; run verdict.sh; rep
has_line Requirement "Source: base: a file committed at the base, which lock.sh read with git" \
  && says Requirement "From: docs/task.md at the base $BASE, blob $BLOB" \
  && says Requirement "Last changed in: commit $wrote by Ann Author <ann@example.com> on $(git -C "$REPO" log -1 --format=%aI "$wrote"): Write the requirement" \
  && has_line Requirement "First line: # Zero divisor" && has_line Requirement "SHA-256: $(json_at "$RUN/lock.json" requirement.sha256)" \
  && ok "Requirement: the path, the base sha, the blob, the commit that last changed it, its sha256 and first line" || bad "base file" "$(section Requirement)"
! not_shown_agent && ok "no source=agent limit for a --base-file lock" || bad "base agent" "$(section "Not shown by this record")"
CHECK_CMD="$(section Re-check | head -n 1)"
[ "$CHECK_CMD" = "bash $SCRIPTS/gate.sh --check --base $BASE --requirement docs/task.md" ] \
  || [ "$CHECK_CMD" = "bash '$SCRIPTS/gate.sh' --check --base $BASE --requirement docs/task.md" ] \
  && ok "Re-check: gate.sh --check with the locked base and --requirement <path>" || bad "re-check base" "$CHECK_CMD"
OUT="$(cd "$REPO" && bash -c "$CHECK_CMD" 2>&1)"; RC=$?; LAST="$(printf '%s\n' "$OUT" | tail -n 1)"
[ "$RC" -eq 0 ] && case "$LAST" in "GATE pass mode=check base=$BASE "*) true ;; *) false ;; esac \
  && ok "run as printed on the tree that passed, it passes" || bad "re-check run" "rc=$RC $OUT"
# A shallow clone whose history ends after the commit that wrote the file.
deep="$REPO"
REPO="$WORK/shallow repo"; git clone -q --depth 1 "file://$deep" "$REPO"
lock --base-file docs/task.md; rep
ends="$(git -C "$REPO" rev-parse HEAD)"
section Requirement | grep -qxF "  git log -1 $ends -- docs/task.md" \
  && says Requirement "this clone is shallow, and its history ends at commit $ends, where every file looks added" \
  && ! section Requirement | grep -q "not recorded" \
  && ok "a shallow clone: the reason git can't name the commit, and the git log that names it in a full clone, not 'not recorded'" \
  || bad "shallow" "$(section Requirement)"

echo "the last review, the reviewer and the /goal line"
passed "review repo"; rep
[ "$(section "Last review")" = "$(printf "From round 1's report:\nVERDICT: Meets requirement\nFINDING pre-existing calc.py:2: an old bug")" ] \
  && ok "Last review: the last round's VERDICT and FINDING lines, a pre-existing one included, as the report block has them" || bad "last review" "$(section "Last review")"
[ "$(section Reviewer)" = "$(printf "Reviewer: same-vendor, not cross-vendor: a Claude reviewer for a Claude implementer\nMode: subagent, round 1\nReviewer's harness: claude-code, as test-first-code-review's report.sh read it\nImplementer's harness: claude-code, as gate.sh read it")" ] \
  && ok "Reviewer: same-vendor, from the reviewer's HARNESS and the implementer's, with the mode" || bad "reviewer" "$(section Reviewer)"
[ "$(section "Suggested /goal")" = "$(printf "For the user's next task, when no /goal was set for this one, filled in from the lock:\n/goal Use review-loop for divide(a, 0) must raise ValueError. Done when the last review-loop status\nline in this conversation, printed after the last edit to the working tree,\nstarts with REVIEW-LOOP PASS, REVIEW-LOOP VERIFIED, REVIEW-LOOP BLOCKED,\nREVIEW-LOOP STOPPED, or REVIEW-LOOP NO-PASS state=blocked or state=stopped.")" ] \
  && grep -qF "$(section "Suggested /goal" | sed -n 3,5p | head -n 1)" "$SKILL_DIR/SKILL.md" \
  && ok "Suggested /goal: SKILL.md's line, filled in with a text lock's first line" || bad "goal" "$(section "Suggested /goal")"
new_repo "$WORK/cross repo"; lock; echo "# change" >> "$REPO/calc.py"
OUT="$(cd "$REPO" && HERDR_ENV=1 bash "$SCRIPTS/gate.sh" --mode herdr --reviewer codex 2>&1)"; GATED="$(printf '%s\n' "$OUT" | tail -n 1)"
reply "Meets requirement" | (cd "$REPO" && env -u CLAUDECODE CODEX_THREAD_ID=t bash "$TFCR_REPORT" | bash "$SCRIPTS/report.sh" >/dev/null 2>&1)
run verdict.sh; rep
has_line Reviewer "Reviewer: cross-vendor: a Codex reviewer for a Claude implementer" && has_line Reviewer "Mode: herdr, round 1" \
  && ok "a Codex reviewer in Herdr for a Claude implementer: cross-vendor" || bad "cross" "$(section Reviewer)"
new_repo "$WORK/unknown repo"; lock; echo "# change" >> "$REPO/calc.py"; gate
reply "Meets requirement" | (cd "$REPO" && env -u CLAUDECODE bash "$TFCR_REPORT" | bash "$SCRIPTS/report.sh" >/dev/null 2>&1)
run verdict.sh; rep
has_line Reviewer "Reviewer: vendor not known: a harness is unknown" && has_line Reviewer "Reviewer's harness: unknown, as test-first-code-review's report.sh read it" \
  && ok "a reviewer whose harness is unknown: the vendor isn't known, and it says so" || bad "unknown" "$(section Reviewer)"
new_repo "$WORK/cannot repo"; lock; echo "# change" >> "$REPO/calc.py"; gate
report "Cannot determine — acme_numerics isn't installed"; run verdict.sh; rep
[ "$(section "Last review")" = "$(printf "From round 1's report:\nVERDICT: Cannot determine\nFINDING lines: none\nMISSING: acme_numerics\nRUN: pip install -r requirements.txt")" ] \
  && ok "Cannot determine: Last review gives MISSING and RUN, and says there's no finding" || bad "cannot last review" "$(section "Last review")"
new_repo "$WORK/long finding repo"; lock; echo "# change" >> "$REPO/calc.py"; gate
long="$(printf 'word%.0s ' $(seq 1 40))"
printf '## Verdict\nDoes not meet requirement\nTree: %s\n\n## Test runs\n| t | 1 failed |\n\n## Findings\n1. **[error]** `calc.py:2` — %s\n' "$(fp)" "$long" | chained >/dev/null
run verdict.sh; rep
[ -z "$(wide)" ] && section "Last review" | grep -q '^FINDING error calc.py:2: word' && section "Last review" | grep -q '^  word' \
  && ok "a long FINDING wraps within 100 columns, its later lines indented" || bad "long finding" "$(section "Last review")"

echo "a run that didn't pass"
# no_pass <state> <what> — NO-PASS state=<state> last, as verify.sh says, non-zero.
no_pass() {
  [ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP NO-PASS state=$1" ] && [ "$LAST" = "$(plain)" ] && [ "$(headings)" = "$HEADINGS" ] \
    && ok "$2, NO-PASS state=$1 last, non-zero" || bad "no-pass $1" "rc=$RC $OUT"
}
new_repo "$WORK/three repo"; lock
echo "# change" >> "$REPO/calc.py"; gate; report "Does not meet requirement — no test"; run verdict.sh
rm "$REPO/tests/test_calc.py"; gate; gate; gate; rep
has_line Outcome "Stopped at the gate for round 2, its third failure in a row. It printed:" \
  && has_line Outcome "  deleted-test tests/test_calc.py" \
  && has_line Outcome "  REVIEW-LOOP STOPPED round=1 reason=integrity" \
  && no_pass stopped "stopped at the gate: Outcome gives the findings that stopped it" || bad "stopped" "$(section Outcome)"
F="$(fp)"
[ "$(section Rounds)" = "$(printf 'round 1: gate pass (allowed 0); verdict Does not meet requirement, CONTINUE; tree %s\nround 2: gate fail (integrity): deleted-test tests/test_calc.py; tree %s\nround 2: gate fail (integrity): deleted-test tests/test_calc.py; tree %s\nround 2: gate fail (integrity): deleted-test tests/test_calc.py; tree %s' \
  "$(json_at "$RUN/round-1/gate.json" tree | cut -c1-12)" "${F:0:12}" "${F:0:12}" "${F:0:12}")" ] \
  && ok "Rounds: a line a gate, every round in order, each failed gate included, with its findings" || bad "rounds" "$(section Rounds)"
[ "$(json_at "$RUN/state.json" gate_fails.2.lines)" = '["deleted-test tests/test_calc.py"]' ] \
  && [ "$(json_at "$RUN/state.json" gate_fails.2.reason)" = integrity ] && [ "$(json_at "$RUN/state.json" gate_fails.2.round)" = 2 ] \
  && ok "state.json keeps each failed gate: its round, reason and the lines it printed" || bad "gate_fails" "$(cat "$RUN/state.json")"

new_repo "$WORK/blocked repo"; lock
echo "# change" >> "$REPO/calc.py"; gate; report "Cannot determine — no test runner here"; run verdict.sh; rep
has_line Outcome "Blocked at round 1: the reviewer's verdict was Cannot determine:" \
  && has_line Outcome "  Cannot determine — no test runner here" \
  && no_pass blocked "BLOCKED by the reviewer: Outcome gives its reason" || bad "blocked" "$(section Outcome)"

new_repo "$WORK/unavailable repo"; put_checks 'lint: true\ntest: no-such-command-for-review-loop\n'; lock
echo "# change" >> "$REPO/calc.py"; gate; rep
has_line Outcome "Blocked at the gate for round 1: a check couldn't run. It printed:" \
  && has_line Outcome "  check test unavailable exit 127" \
  && no_pass blocked "BLOCKED by a check that couldn't run: Outcome names it" || bad "unavailable" "$(section Outcome)"
has_line Rounds "round 1: gate fail (checks-unavailable): check test unavailable exit 127; tree $(fp | cut -c1-12)" \
  && ok "and Rounds lists that failed gate, with the check" || bad "unavailable rounds" "$(section Rounds)"

new_repo "$WORK/open repo"; lock
echo "# change" >> "$REPO/calc.py"; gate; rep
has_line Outcome "Unfinished: round 1 is open. It was gated, and no verdict is recorded." \
  && has_line Outcome "  $GATED" && has_line Rounds "round 1: gate pass (allowed 0); no verdict yet: the round is open; tree $(fp | cut -c1-12)" \
  && no_pass open "an open round with no verdict: Outcome says it's unfinished" || bad "open" "$OUT"

new_repo "$WORK/checks fail repo"; put_checks 'test: test ! -e fail.flag\n'; lock
echo "# change" >> "$REPO/calc.py"; touch "$REPO/fail.flag"; gate; rep
has_line Outcome "Unfinished: the last gate, for round 1, failed, on:" && has_line Outcome "  check test exit 1" \
  && has_line Outcome "  GATE fail reason=checks findings=1" \
  && no_pass locked "a gate that failed on a check, the run not ended" || bad "checks fail" "$OUT"
rm "$REPO/fail.flag"; gate; report "Meets requirement"; run verdict.sh; rep
[ "$(section Rounds | grep -c '^round 1: ')" = 2 ] && section Rounds | head -n 1 | grep -q '^round 1: gate fail (checks): check test exit 1; tree ' \
  && section Rounds | sed -n 2p | grep -q '^round 1: gate pass (allowed 0); verdict Meets requirement, PASS; tree ' \
  && ok "then a pass: Rounds has the failed gate, then the gate that opened the round" || bad "checks rounds" "$(section Rounds)"

new_repo "$WORK/max repo"; lock --text-file "$WORK/req.txt" --max-rounds 1
round "Does not meet requirement"; echo "# again" >> "$REPO/calc.py"; gate; rep
has_line Outcome "Stopped by the round limit: max_rounds=1." && no_pass stopped "the round limit" || bad "max" "$(section Outcome)"

new_repo "$WORK/locked repo"; lock; rep
has_line Outcome "Unfinished: no round was gated." && [ "$(section Rounds)" = none ] \
  && no_pass locked "locked, no round: Outcome says so, none under Rounds" || bad "locked" "$OUT"

echo "no run"
new_repo "$WORK/no run repo"; rep
[ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP NO-PASS state=no-run" ] && ok "no current run → REVIEW-LOOP NO-PASS state=no-run, non-zero" || bad "no run" "rc=$RC $OUT"
[ ! -e "$REVIEW_LOOP_HOME/$(printf '%s' "$REPO" | python3 -c 'import hashlib, sys; print(hashlib.sha256(sys.stdin.buffer.read()).hexdigest()[:16])')" ] \
  && ok "and it made no directory for the repo" || bad "no run dir" "made one"

echo "checks"
new_repo "$WORK/checks repo"
put_checks 'lint: true\ntypecheck: absent\nbuild: rm -f scratch.txt && echo built > out.txt\n'
lock; printf 'scratch\n' > "$REPO/scratch.txt"; echo "# change" >> "$REPO/calc.py"
gate; report "Meets requirement"; run verdict.sh; rep
s1="$(json_at "$RUN/round-1/gate.json" checks.0.seconds)"; s3="$(json_at "$RUN/round-1/gate.json" checks.2.seconds)"
[ "$(section Checks)" = "$(printf "From round 1's gate:\nlint: pass, exit 0, %ss: true\ntypecheck: absent, not run\nbuild: pass, exit 0, %ss: rm -f scratch.txt && echo built > out.txt" "$s1" "$s3")" ] \
  && ok "Checks: each check with its outcome, exit status, time and command, and the absent one" || bad "checks" "$(section Checks)"
[ "$(section "Flagged for the reviewer")" = "$(printf "From round 1's gate:\nwritten-by-checks out.txt\nremoved-by-checks scratch.txt")" ] \
  && ok "Flagged: a path a check wrote and one it removed" || bad "flagged" "$(section "Flagged for the reviewer")"
! section "Not shown by this record" | grep -q "No check list" && ok "with a check list, no 'No check list' limit" || bad "no check list" "$(section "Not shown by this record")"

echo "the scripts that ran"
# Locked from a copy outside the repo, then that copy edited: gate.sh and
# verdict.sh run the locked copy, and the record says so.
new_repo "$WORK/edited repo"; C="$WORK/edited copy"; mkdir -p "$C"; cp "$SCRIPTS"/* "$C/"
keep="$SCRIPTS"; SCRIPTS="$C"
lock; printf '\n# edited after the lock\n' >> "$C/review_loop.py"; NEW="$(id_of "$C")"
echo "# change" >> "$REPO/calc.py"; gate; report "Meets requirement"; run verdict.sh; rep
SCRIPTS="$keep"
[ "$NEW" != "$ID" ] && [ "$(json_at "$RUN/round-1/gate.json" called)" = "$NEW" ] && [ "$(json_at "$RUN/round-1/gate.json" scripts)" = "$ID" ] \
  && [ "$(json_at "$RUN/state.json" rounds.1.called)" = "$NEW" ] && [ "$(json_at "$RUN/state.json" rounds.1.scripts)" = "$ID" ] \
  && ok "gate.json and the round's record in state.json hold called and scripts, different" || bad "called" "$(cat "$RUN/round-1/gate.json")"
has_line Scripts "Locked: $ID, copied to:" && has_line Scripts "  $RUN/scripts" && has_line Scripts "round 1 gate: called $NEW, ran $ID" \
  && has_line Scripts "round 1 verdict: called $NEW, ran $ID" \
  && ok "Scripts: the lock's id, and the round's called and run ids, side by side" || bad "scripts" "$(section Scripts)"
[ "$(section Relaxed)" = "$(printf 'round 1 gate: called from scripts %s, ran the locked copy %s\nround 1 verdict: called from scripts %s, ran the locked copy %s' "$NEW" "$ID" "$NEW" "$ID")" ] \
  && ok "and Relaxed lists the round, with both ids" || bad "relaxed scripts" "$(section Relaxed)"
passed "unedited repo"; rep
[ "$(json_at "$RUN/round-1/gate.json" called)" = "$ID" ] && [ "$(json_at "$RUN/round-1/gate.json" scripts)" = "$ID" ] \
  && [ "$(json_at "$RUN/state.json" rounds.1.called)" = "$ID" ] && has_line Scripts "round 1 gate: called $ID, ran $ID" \
  && [ "$(section Relaxed)" = none ] && ok "no edit: called and scripts the same, and Relaxed doesn't list it" || bad "unedited" "$OUT"
# REVIEW_LOOP_CALLED from the environment isn't taken: the wrapper sets it,
# and no check run by the gate sees it.
new_repo "$WORK/env repo"; put_checks 'env: test -z "${REVIEW_LOOP_CALLED:-}"\n'; lock
echo "# change" >> "$REPO/calc.py"; REVIEW_LOOP_CALLED=0123456789ab gate
[ "$RC" -eq 0 ] && [ "$(json_at "$RUN/round-1/gate.json" called)" = "$ID" ] \
  && ok "a REVIEW_LOOP_CALLED in the environment is the wrapper's to set, and no check sees it" || bad "env" "rc=$RC $OUT"

echo "re-check, from a copy outside the repo"
passed "recheck repo"
C="$WORK/home copy/scripts"; mkdir -p "$C"; cp "$SCRIPTS"/* "$C/"
OUT="$(cd "$REPO" && bash "$C/verify.sh" --report 2>&1)"; RC=$?
CHECK_CMD="$(section Re-check | head -n 1)"
[ "$CHECK_CMD" = "bash '$C/gate.sh' --check --base $(json_at "$RUN/lock.json" base)" ] \
  && has_line Re-check "Run it from the skill as installed in your home directory, not a copy in the repo." \
  && ok "Re-check: the command for this run, from the copy the report ran from" || bad "re-check" "$(section Re-check)"
OUT="$(cd "$REPO" && bash -c "$CHECK_CMD" 2>&1)"; RC=$?; LAST="$(printf '%s\n' "$OUT" | tail -n 1)"
[ "$RC" -eq 0 ] && case "$LAST" in "GATE pass mode=check base="*) true ;; *) false ;; esac \
  && ok "run as printed, on the tree the pass was for, it passes" || bad "re-check run" "rc=$RC $OUT"
I="$REPO/.agents/skills/review-loop/scripts"; mkdir -p "$I"; cp "$SCRIPTS"/* "$I/"; printf '.agents/\n' > "$REPO/.git/info/exclude"
OUT="$(cd "$REPO" && bash "$I/verify.sh" --report 2>&1)"
says Re-check "These scripts sit inside the repo, where the change can edit them: run it from the skill as installed in your home directory instead." \
  && ok "run from a copy inside the repo, it says to use the one in the home directory" || bad "inside" "$(section Re-check)"

echo "a run recorded before the report"
new_repo "$WORK/older repo"; lock
rm "$REPO/tests/test_calc.py"; gate; git -C "$REPO" checkout -q -- tests
echo "# change" >> "$REPO/calc.py"; gate
# Its gate.json as gate.sh wrote it before called and gone_tests, before
# verdict.sh records it in the ledger; then the state as verdict.sh wrote it
# before called, scripts and the failed gates; and a lock with no scripts.
python3 - "$RUN/round-1/gate.json" <<'PY'
import json, sys
g = json.load(open(sys.argv[1]))
del g["called"], g["gone_tests"], g["scripts"], g["mode"], g["harness"]
json.dump(g, open(sys.argv[1], "w"), indent=2, sort_keys=True)
PY
report "Meets requirement"; run verdict.sh
python3 - "$RUN" <<'PY'
import hashlib, json, os, shutil, sys
run = sys.argv[1]
p = os.path.join(run, "state.json")
s = json.load(open(p))
del s["gate_fails"]
for r in s["rounds"].values():
    del r["called"], r["scripts"], r["mode"], r["harness"], r["reviewer_harness"]
    open(os.path.join(run, "round-1", "report.md"), "w").write("## Verdict\nMeets requirement\nTree: %s\n" % r["tree"])
json.dump(s, open(p, "w"))
p = os.path.join(run, "lock.json")
lk = json.load(open(p))
del lk["scripts"]
open(p, "w").write(json.dumps(lk, indent=2, sort_keys=True) + "\n")
shutil.rmtree(os.path.join(run, "scripts"))
rows = []
for row in open(os.path.join(run, "ledger.sha256")).read().splitlines():
    want, name = row.split("  ", 1)
    if not name.startswith("scripts/"):
        rows.append("%s  %s" % (hashlib.sha256(open(os.path.join(run, name), "rb").read()).hexdigest(), name))
open(os.path.join(run, "ledger.sha256"), "w").write("\n".join(rows) + "\n")
PY
rep
[ "$RC" -eq 0 ] && case "$LAST" in "REVIEW-LOOP VERIFIED round=1 "*) true ;; *) false ;; esac && [ "$(headings)" = "$HEADINGS" ] \
  && ok "it still reports, every heading, and ends VERIFIED" || bad "older" "rc=$RC $OUT"
has_line Scripts "Locked: not recorded" && has_line Scripts "round 1 gate: called not recorded, ran not recorded" \
  && has_line Scripts "round 1 verdict: called not recorded, ran not recorded" \
  && has_line Scripts "failed gates: not recorded" \
  && [ "$(section "Flagged for the reviewer")" = "$(printf "From round 1's gate:\ngone tests: not recorded")" ] \
  && ok "a missing fact prints not recorded" || bad "not recorded" "$OUT"
[ "$(section "Last review")" = "$(printf "From round 1's report:\nVERDICT: Meets requirement\nFINDING, MISSING and RUN lines: not recorded: a report from before the report block")" ] \
  && has_line Reviewer "Reviewer: not recorded: the run's record doesn't hold both harnesses" && has_line Reviewer "Mode: not recorded, round 1" \
  && ok "a report from before the report block: Last review gives the recorded verdict, and Last review and Reviewer say what isn't recorded" \
  || bad "older last review" "$(section "Last review"; section Reviewer)"
[ "$(section Rounds)" = "$(printf 'round 1: gate pass (allowed 0); verdict Meets requirement, PASS; tree %s\nfailed gates: not recorded' "$(json_at "$RUN/round-1/gate.json" tree | cut -c1-12)")" ] \
  && ok "with no failed gates kept, Rounds shows what the round directories hold, and says the failed gates aren't recorded" \
  || bad "older rounds" "$(section Rounds)"
# A run stopped at the gate by three failures before the checks, from
# before failed gates were kept: nothing on disk names them.
new_repo "$WORK/older stopped repo"; lock
git -C "$REPO" rm -q tests/test_calc.py; gate; gate; gate
python3 - "$RUN/state.json" <<'PY'
import json, sys
s = json.load(open(sys.argv[1]))
del s["gate_fails"]
json.dump(s, open(sys.argv[1], "w"))
PY
rep
has_line Outcome "Stopped at the gate, reason=integrity; the findings that stopped it: not recorded" \
  && [ "$(section Rounds)" = "failed gates: not recorded" ] && no_pass stopped "an older run stopped at the gate: Rounds says its failed gates aren't recorded, not none" \
  || bad "older stopped" "$OUT"
# A --base-file lock from before lock.json recorded the commit.
new_repo "$WORK/older base repo"; mkdir -p "$REPO/docs"; printf 'divide(a, 0) must raise ValueError.\n' > "$REPO/docs/task.md"; commit_all task
lock --base-file docs/task.md
python3 - "$RUN" <<'PY'
import hashlib, json, os, sys
run = sys.argv[1]
p = os.path.join(run, "lock.json")
lk = json.load(open(p))
del lk["requirement"]["commit"]
open(p, "w").write(json.dumps(lk, indent=2, sort_keys=True) + "\n")
rows = []
for row in open(os.path.join(run, "ledger.sha256")).read().splitlines():
    want, name = row.split("  ", 1)
    rows.append("%s  %s" % (hashlib.sha256(open(os.path.join(run, name), "rb").read()).hexdigest(), name))
open(os.path.join(run, "ledger.sha256"), "w").write("\n".join(rows) + "\n")
PY
rep
has_line Requirement "Last changed in: not recorded" && no_pass locked "a base-file lock with no commit recorded: Last changed in: not recorded" \
  || bad "older base" "$(section Requirement)"

echo "a stat-dirty index"
# A tracked file rewritten with the bytes it had: git status and porcelain
# git diff refresh the index and write it back, which a report mustn't.
passed "dirty index repo"
cp "$REPO/tests/test_calc.py" "$WORK/same.py"; touch -d '+2 seconds' "$WORK/same.py"; cp -p "$WORK/same.py" "$REPO/tests/test_calc.py"
before="$(snapshot)"
rep
[ "$RC" -eq 0 ] && [ "$(snapshot)" = "$before" ] \
  && ok "verify.sh --report changes no file in the run, the working tree or .git/, the index included" \
  || bad "dirty index, report" "rc=$RC $(diff <(echo "$before") <(snapshot))"
OUT="$(cd "$REPO" && bash "$SCRIPTS/verify.sh" 2>&1)"; RC=$?
[ "$RC" -eq 0 ] && [ "$(snapshot)" = "$before" ] && ok "nor does plain verify.sh" || bad "dirty index, verify" "rc=$RC $(diff <(echo "$before") <(snapshot))"
OUT="$(cd "$REPO" && GIT_OPTIONAL_LOCKS=0 git diff --stat HEAD 2>&1)"
[ "$(snapshot)" != "$before" ] && ok "where git diff, run as the report ran it before, writes the index: the case is real" \
  || bad "the dirty index" "git diff left .git/index alone"

echo "long lines"
# A long author, subject, first line, allow path, check command and test
# path: the report wraps what it builds at 100 columns, each path whole.
new_repo "$WORK/long repo"
deep="tests/a nested directory/with a long name of its own"
mkdir -p "$REPO/$deep"; printf 'def test_old():\n    pass\n' > "$REPO/$deep/test_old_behaviour.py"
mkdir -p "$REPO/docs"
printf '%s\n\nreview-loop-allow: %s/test_old_behaviour.py\n' \
  "divide(a, 0) must raise ValueError, and every caller that relied on ZeroDivisionError must be found and changed too" "$deep" \
  > "$REPO/docs/task.md"
# The check list is written here, not through put_checks, which would
# commit it, and everything else, before the long author's commit could.
mkdir -p "$REPO/.agents/review-loop"
printf '%s\n' 'test: python3 -c "import calc" && test -d tests && echo "the checks ran from the top of the repository, as they should"' \
  > "$REPO/.agents/review-loop/checks.txt"
(cd "$REPO" && git add -A && GIT_AUTHOR_NAME="Alexandra Bartholomew-Constantinople" GIT_AUTHOR_EMAIL=alexandra.bartholomew@example.com \
  git commit -qm "Write down the requirement for the zero divisor, with the allow line the old test needs")
LONG_AUTHOR="Alexandra Bartholomew-Constantinople"
LONG_SUBJECT="Write down the requirement for the zero divisor, with the allow line the old test needs"
[ "$(git -C "$REPO" log -1 --format='%an %s')" = "$LONG_AUTHOR $LONG_SUBJECT" ] \
  && ok "the long author and subject made the base's last commit" || bad "long commit" "$(git -C "$REPO" log -1 --format='%an %s')"
lock --base-file docs/task.md
git -C "$REPO" rm -q "${deep:?}/test_old_behaviour.py"; echo "# change" >> "$REPO/calc.py"
round "Does not meet requirement — a reason long enough to need wrapping in the report, which it gets"
echo "# again" >> "$REPO/calc.py"; gate; report "Meets requirement"; run verdict.sh; rep
says Requirement "by $LONG_AUTHOR <alexandra.bartholomew@example.com> on" && says Requirement ": $LONG_SUBJECT" \
  && says "Base and tree" "$LONG_AUTHOR $LONG_SUBJECT" \
  && ok "Last changed in: and Base: name the long author and subject" || bad "long author" "$(section Requirement) / $(section "Base and tree")"
[ -z "$(wide)" ] && ok "every line of that report fits in 100 columns, but for a status line or a command" || bad "wide" "$(wide)"
says Relaxed "allowed deleted-test $deep/test_old_behaviour.py, rounds 1, 2" && says Rounds "allowed deleted-test $deep/test_old_behaviour.py;" \
  && ok "and a path with spaces that it wraps around is never split" || bad "paths" "$(section Relaxed) / $(section Rounds)"
[ -z "$WIDE" ] && ok "no report in this file printed a line wider than 100 columns, but for a status line or a command" \
  || bad "wide lines" "$WIDE"

finish
