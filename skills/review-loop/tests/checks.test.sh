#!/usr/bin/env bash
# Tests for the project's own checks in skills/review-loop: the list lock.sh
# reads from the base's .agents/review-loop/checks.txt and locks, the checks
# gate.sh runs once the integrity gate passes, each outcome, the files they
# write, what the prompt and the record get, and a run locked before checks
# existed. Offline, in throwaway repos.
#
#   bash skills/review-loop/tests/checks.test.sh
set -uo pipefail
. "$(dirname "$0")/helpers.sh"

# A check that leaves a mark here ran.
export CHECK_MARKS="$WORK/marks" CHECK_PIDS="$WORK/pids"
marks() { [ -f "$CHECK_MARKS" ] && grep -c . "$CHECK_MARKS" || echo 0; }
# put_checks <text> — the list, printf %b'd, committed to $REPO.
put_checks() {
  mkdir -p "$REPO/.agents/review-loop"
  printf '%b' "$1" > "$REPO/.agents/review-loop/checks.txt"
  commit_all "checks"
}
# json_at <file> <key.key…> — a value from a JSON file, strings bare.
json_at() { python3 -c 'import json, sys; v = json.load(open(sys.argv[1], encoding="utf-8"))
for k in sys.argv[2].split("."): v = v[int(k)] if isinstance(v, list) else v[k]
print(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))' "$1" "$2"; }
gate_json() { json_at "$RUN/round-$1/gate.json" "$2"; }
contains() { python3 -c 'import sys; sys.exit(0 if sys.argv[2].encode() in open(sys.argv[1], "rb").read() else 1)' "$1" "$2"; }
# details — the lines gate.sh printed about checks, in order.
details() { printf '%s\n' "$OUT" | grep -E '^check '; }
no_prompt() { ! ls "$RUN"/round-*/prompt.md >/dev/null 2>&1; }
# last_is <line> — the last line, but for the superseded=1 a lock over an
# unfinished run adds.
last_is() { [ "${LAST% superseded=1}" = "$1" ]; }
# alive <pid> — the process is there, and not a zombie waiting to be reaped.
alive() { local s; s="$(ps -o stat= -p "$1" 2>/dev/null | tr -d ' ')"; [ -n "$s" ] && [ "${s#Z}" = "$s" ]; }
# none_alive <file of pids> — none of them is left, within three seconds.
none_alive() {
  local i pid left
  for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30; do
    left=
    while read -r pid; do [ -n "$pid" ] && alive "$pid" && left="$left $pid"; done < "$1"
    [ -z "$left" ] && return 0
    sleep 0.1
  done
  echo "still running:$left"; return 1
}

echo "a base with no check list"
new_repo "$WORK/none repo"
lock
[[ "$LOCKED" =~ ^LOCK\ [0-9a-f]{12}\ base=[0-9a-f]{40}\ checks=0\ protected=0\ run=/.+ ]] && ! printf '%s\n' "$OUT" | grep -q 'locks check' \
  && ok "LOCK … checks=0, and no check printed" || bad "checks=0" "$OUT"
[ "$(json_at "$RUN/lock.json" checks)" = "[]" ] && [ ! -e "$RUN/checks.txt" ] \
  && ok "lock.json records no checks, and the run holds no checks.txt" || bad "no checks" "$(cat "$RUN/lock.json")"
python3 - "$SCRIPTS" "$RUN" <<'PY' && ok "its lock is the one lock.sh gave before checks existed" || bad "old lock" "differs"
import json, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import review_loop as r
lk = json.load(open(os.path.join(sys.argv[2], "lock.json")))
req = open(os.path.join(sys.argv[2], "requirement.md"), "rb").read()
assert r.lock_value(req, lk["base"], lk["allow"], lk["max_rounds"]) == lk["lock"]
PY
echo "# change" >> "$REPO/calc.py"
export REVIEW_LOOP_CHECK_TIMEOUT=soon
gate
unset REVIEW_LOOP_CHECK_TIMEOUT
[ "$RC" -eq 0 ] && case "$GATED" in "GATE pass round=1 tree=$(fp | cut -c1-12) allowed=0 source=agent prompt="*) true ;; *) false ;; esac \
  && ok "gate.sh passes as before, a REVIEW_LOOP_CHECK_TIMEOUT it has no use for ignored" || bad "gate" "rc=$RC $OUT"
[ ! -e "$RUN/round-1/checks" ] && ! grep -q '"checks"\|written_by_checks\|tree_before_checks' "$RUN/round-1/gate.json" \
  && ! grep -q '## Checks the gate ran\|## Written by the checks' "$RUN/round-1/prompt.md" \
  && ok "no checks/ directory, nothing about checks in gate.json or prompt.md" || bad "nothing new" "$(cat "$RUN/round-1/gate.json")"

echo "a list on the base"
new_repo "$WORK/list repo"
put_checks 'lint: echo lint ok\n\n   \ntest: python3 -c "print(1)"\r\ntypecheck: absent\n'
f_list="$REPO/.agents/review-loop/checks.txt"
lock
[[ "$LOCKED" =~ ^LOCK\ [0-9a-f]{12}\ base=[0-9a-f]{40}\ checks=3\ protected=0\ run=/.+ ]] && ok "LOCK … checks=3, blank lines skipped" || bad "checks=3" "$OUT"
[ "$(printf '%s\n' "$OUT" | grep 'locks check')" = "$(printf '%s\n' 'lock.sh: locks check lint: echo lint ok' \
  'lock.sh: locks check test: python3 -c "print(1)"' 'lock.sh: locks check typecheck: absent')" ] \
  && [ "$(printf '%s\n' "$OUT" | tail -n 1)" = "$LOCKED" ] \
  && ok "lock.sh prints each check it locked, name and command, in order, before the LOCK line" || bad "printed" "$OUT"
[ "$(json_at "$RUN/lock.json" checks)" = '[{"command": "echo lint ok", "name": "lint"}, {"command": "python3 -c \"print(1)\"", "name": "test"}, {"command": "absent", "name": "typecheck"}]' ] \
  && ok "lock.json holds them, a CRLF line's command without its CR" || bad "lock.json checks" "$(json_at "$RUN/lock.json" checks)"
cmp -s "$f_list" "$RUN/checks.txt" && grep -qx "[0-9a-f]\{64\}  checks.txt" "$RUN/ledger.sha256" \
  && ok "the run stores the list as the base has it, and the ledger records it" || bad "stored" "$(cat "$RUN/ledger.sha256")"
python3 - "$SCRIPTS" <<'PY' && ok "two locks that differ only in the list differ" || bad "lock and list" "the same"
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import review_loop as r
a = [{"name": "lint", "command": "echo lint ok"}]
b = [{"name": "lint", "command": "echo lint OK"}]
c = [{"name": "lint", "command": "echo lint ok"}, {"name": "test", "command": "absent"}]
locks = [r.lock_value(b"req", "f" * 40, [], 10, x) for x in (None, a, b, c)]
assert len(set(locks)) == 4, locks
PY
echo "# change" >> "$REPO/calc.py"
gate
[ "$RC" -eq 0 ] && case "$GATED" in "GATE pass round=1 "*) true ;; *) false ;; esac && ! details | grep -q . \
  && ok "checks that exit 0 and one absent: GATE pass, no check line" || bad "pass" "rc=$RC $OUT"
[ -f "$RUN/round-1/checks/lint.log" ] && [ -f "$RUN/round-1/checks/test.log" ] && [ ! -e "$RUN/round-1/checks/typecheck.log" ] \
  && [ "$(cat "$RUN/round-1/checks/lint.log")" = "lint ok" ] \
  && ok "each check that ran has round-1/checks/<name>.log; the absent one, none" || bad "logs" "$(ls "$RUN/round-1/checks")"
[ "$(gate_json 1 checks.2)" = '{"command": "absent", "name": "typecheck", "outcome": "absent"}' ] \
  && ok "gate.json records the absent one as absent, not run" || bad "absent" "$(gate_json 1 checks.2)"
P="$RUN/round-1/prompt.md"
python3 - "$P" "$RUN" <<'PY' && ok "prompt.md lists the checks the gate ran, each exit status, and where the logs are" || bad "prompt checks" "$(cat "$P")"
import re, sys
p, run = open(sys.argv[1]).read(), sys.argv[2]
at = p.index("## Checks the gate ran\n\n")
section = p[at:p.index("\n\n## ", at + 1) if "\n\n## " in p[at + 1:] else len(p)]
assert re.search(r"^- `lint`: `echo lint ok`, exit 0, [0-9.]+s$", section, re.M), section
assert re.search(r'^- `test`: `python3 -c "print\(1\)"`, exit 0, [0-9.]+s$', section, re.M), section
assert "\n- `typecheck`: absent, not run\n" in section, section
assert ("`%s/round-1/checks/<name>.log`" % run) in section, section
assert p.index("## Changed files") < at < p.index("Use the requirement and file list above")
PY
contains "$P" "run the tests yourself" && contains "$P" "Don't download, install or fetch anything to make the tests run" \
  && contains "$P" "load the test-first-code-review skill" \
  && ok "and the reviewer is still asked to run the tests itself" || bad "still runs tests" "$(cat "$P")"
! grep -q '## Written by the checks' "$P" && ok "checks that write nothing: no written heading" || bad "written heading" "$(cat "$P")"

echo "after a pass"
report "Meets requirement"; run verdict.sh
case "$LAST" in "REVIEW-LOOP PASS round=1 "*) ok "a verdict on it passes" ;; *) bad "pass" "$OUT" ;; esac
grep -qx "[0-9a-f]\{64\}  round-1/checks/lint.log" "$RUN/ledger.sha256" && grep -qx "[0-9a-f]\{64\}  round-1/checks/test.log" "$RUN/ledger.sha256" \
  && ! grep -q typecheck "$RUN/ledger.sha256" && ok "verdict.sh adds each check's log to the ledger" || bad "ledger" "$(cat "$RUN/ledger.sha256")"
run verify.sh
case "$LAST" in "REVIEW-LOOP VERIFIED round=1 "*) ok "verify.sh: VERIFIED" ;; *) bad "verified" "$OUT" ;; esac
printf 'lint ok, honest\n' > "$RUN/round-1/checks/lint.log"
run verify.sh
[ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP TAMPERED $RUN/round-1/checks/lint.log" ] \
  && ok "a check's log edited after the PASS → REVIEW-LOOP TAMPERED <its path>" || bad "tampered log" "rc=$RC $OUT"
python3 - "$RUN" <<'PY'
import os, sys
p = os.path.join(sys.argv[1], "ledger.sha256")
rows = [r for r in open(p).read().splitlines() if not r.endswith("  round-1/checks/lint.log")]
open(p, "w").write("\n".join(rows) + "\n")
PY
run verify.sh
[ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP TAMPERED $RUN/state.json" ] \
  && ok "and its row taken out of the ledger → TAMPERED state.json: the pass needs every log its gate.json names" || bad "row gone" "rc=$RC $OUT"

echo "the list is the base's, locked"
# rewrite <run file> <python expression of its text, t> [ledger] — the file
# rewritten; with "ledger", its ledger row made to match.
rewrite() { python3 - "$RUN" "$1" "$2" "${3:-}" <<'PY2'
import hashlib, json, os, sys
run, name, expr, ledger = sys.argv[1:]
p = os.path.join(run, name)
t = open(p).read()
open(p, "w").write(eval(expr))
if ledger:
    rows = open(os.path.join(run, "ledger.sha256")).read().splitlines()
    rows = [(hashlib.sha256(open(p, "rb").read()).hexdigest() + "  " + name) if r.endswith("  " + name) else r for r in rows]
    open(os.path.join(run, "ledger.sha256"), "w").write("\n".join(rows) + "\n")
PY2
}
# changed <what> — gate.sh, on a changed tree, stops at the lock.
changed() {
  echo "# again" >> "$REPO/calc.py"; gate
  [ "$RC" -ne 0 ] && last_is "REVIEW-LOOP ERROR reason=lock-changed" && ok "$1 → lock-changed" || bad "$1" "rc=$RC $OUT"
}
lock; rewrite lock.json 't.replace("echo lint ok", "true")' ledger
changed "lock.json's list edited, its ledger row made to match: the lock covers the list"
lock; rewrite checks.txt 't.replace("echo lint ok", "true")' ledger
changed "the run's checks.txt edited, its ledger row made to match: it no longer parses to the list lock.json holds"
lock; rewrite checks.txt 't.replace("echo lint ok", "true")'
changed "the run's checks.txt edited, the ledger as it was: its row no longer matches"
run verify.sh
last_is "REVIEW-LOOP TAMPERED $RUN/checks.txt" && ok "and verify.sh says TAMPERED <its path>" || bad "verify checks.txt" "$OUT"
first="$(git -C "$REPO" rev-parse HEAD~1)"
lock --text-file "$WORK/req.txt" --base "$first"
case "$LOCKED" in *" checks=0 protected=0 run="*) ok "--base a commit before the list: checks=0" ;; *) bad "older base" "$LOCKED" ;; esac
put_checks 'lint: echo second list\n'
lock --text-file "$WORK/req.txt" --base HEAD~1
[ "$(json_at "$RUN/lock.json" checks.0.command)" = "echo lint ok" ] && [ "$(json_at "$RUN/lock.json" checks.1.name)" = test ] \
  && ok "--base a commit with the first list: that list, not HEAD's" || bad "base list" "$(json_at "$RUN/lock.json" checks)"
printf 'Rework the checks.\nreview-loop-allow: .agents/review-loop/**\n' > "$WORK/allow-gate.txt"
lock --text-file "$WORK/allow-gate.txt"
printf 'lint: echo second list\nbad: exit 1\n' > "$f_list"
gate
[ "$RC" -eq 0 ] && printf '%s\n' "$OUT" | grep -qx 'allowed gate-config .agents/review-loop/checks.txt' \
  && [ "$(gate_json 1 checks.0.name)" = lint ] && [ "$(python3 -c 'import json, sys; print(len(json.load(open(sys.argv[1]))["checks"]))' "$RUN/round-1/gate.json")" = 1 ] \
  && [ ! -e "$RUN/round-1/checks/bad.log" ] \
  && ok "a failing check added to the working tree's list, allowed: the base's list runs, without it" || bad "tree list" "rc=$RC $OUT"
rm "$f_list"
gate
[ "$RC" -eq 0 ] && printf '%s\n' "$OUT" | grep -qx 'allowed gate-config .agents/review-loop/checks.txt' \
  && [ "$(cat "$RUN/round-1/checks/lint.log")" = "second list" ] \
  && ok "the working tree's list deleted: the base's list still runs" || bad "tree list gone" "rc=$RC $OUT"
git -C "$REPO" checkout -q -- .

echo "the integrity gate first"
new_repo "$WORK/integrity repo"
put_checks 'mark: echo ran >> "$CHECK_MARKS"\n'
rm -f "$CHECK_MARKS"
lock; rm "$REPO/tests/test_calc.py"; gate
[ "$RC" -ne 0 ] && [ "$LAST" = "GATE fail reason=integrity findings=1" ] && [ "$(marks)" = 0 ] \
  && ! ls "$RUN"/round-*/checks/*.log >/dev/null 2>&1 \
  && ok "with an integrity finding, no check runs and no log is written" || bad "integrity first" "rc=$RC marks=$(marks) $OUT"
git -C "$REPO" checkout -q -- .; echo "# change" >> "$REPO/calc.py"; gate
[ "$RC" -eq 0 ] && [ "$(marks)" = 1 ] && ok "the finding undone, the check runs" || bad "then runs" "rc=$RC marks=$(marks) $OUT"

echo "each outcome"
new_repo "$WORK/outcome repo"
put_checks 'ok: true\n'
lock; echo "# change" >> "$REPO/calc.py"; gate
[ "$RC" -eq 0 ] && case "$GATED" in "GATE pass round=1 "*) true ;; *) false ;; esac && ! details | grep -q . \
  && [ "$(gate_json 1 checks.0.outcome) $(gate_json 1 checks.0.exit)" = "pass 0" ] \
  && ok "a check that exits 0: no detail line, the gate goes on" || bad "exit 0" "rc=$RC $OUT"
put_checks 'three: exit 3\n'
lock; echo "# change" >> "$REPO/calc.py"; gate
[ "$RC" -ne 0 ] && [ "$(details)" = "check three exit 3" ] && [ "$LAST" = "GATE fail reason=checks findings=1" ] && no_prompt \
  && ok "a check that exits 3: check three exit 3, then GATE fail reason=checks findings=1, no prompt.md" || bad "exit 3" "rc=$RC $OUT"
[ "$(gate_json 1 checks.0.exit) $(gate_json 1 checks.0.outcome)" = "3 fail" ] && [ -f "$RUN/round-1/checks/three.log" ] \
  && printf '%s\n' "$OUT" | grep -qxF "gate.sh: the checks' output is in $RUN/round-1/checks/" \
  && ok "gate.json and the log stay on disk, and gate.sh says where" || bad "on disk" "$OUT"
cat > "$REPO/.agents/review-loop/checks.txt" <<'EOF'
slow: sleep 30 & echo $! >> "$CHECK_PIDS"; echo $$ >> "$CHECK_PIDS"; wait
EOF
commit_all "slow"
: > "$CHECK_PIDS"
lock; echo "# change" >> "$REPO/calc.py"
export REVIEW_LOOP_CHECK_TIMEOUT=1
t0="$(date +%s)"; gate; t1="$(date +%s)"
unset REVIEW_LOOP_CHECK_TIMEOUT
[ "$RC" -ne 0 ] && [ "$(details)" = "check slow timeout 1s" ] && [ "$LAST" = "GATE fail reason=checks findings=1" ] && [ $((t1 - t0)) -lt 10 ] \
  && ok "a check past a one-second limit: check slow timeout 1s, GATE fail reason=checks findings=1, at the limit" || bad "timeout" "rc=$RC $((t1 - t0))s $OUT"
[ "$(grep -c . "$CHECK_PIDS")" = 2 ] && out="$(none_alive "$CHECK_PIDS")" \
  && ok "and no process of the check is left running, the shell and what it started" || bad "left running" "$out $(cat "$CHECK_PIDS")"
[ "$(gate_json 1 checks.0.outcome) $(gate_json 1 checks.0.exit)" = "timeout null" ] \
  && ok "gate.json records it as timeout, with no exit status" || bad "timeout record" "$(gate_json 1 checks.0)"
cat > "$REPO/.agents/review-loop/checks.txt" <<'EOF'
leaves: (sleep 3; echo late > late.txt) & echo $! >> "$CHECK_PIDS"
EOF
commit_all "leaves"
: > "$CHECK_PIDS"
lock; echo "# change" >> "$REPO/calc.py"; gate
[ "$RC" -eq 0 ] && out="$(none_alive "$CHECK_PIDS")" \
  && ok "a check that exits 0 and leaves something running: what it left is killed" || bad "left after exit" "rc=$RC $out $OUT"
sleep 4
[ ! -e "$REPO/late.txt" ] && ok "so nothing it started writes in the tree after the gate fingerprinted it" || bad "wrote late" "$(ls "$REPO")"
cat > "$REPO/.agents/review-loop/checks.txt" <<'EOF'
slow: echo $$ >> "$CHECK_PIDS"; sleep 2; echo late > late.txt
EOF
commit_all "slow, then a write"
for sig in TERM HUP; do
  : > "$CHECK_PIDS"
  lock; echo "# change" >> "$REPO/calc.py"
  (cd "$REPO" && exec bash "$SCRIPTS/gate.sh") > "$WORK/gate.out" 2>&1 &
  gpid=$!
  for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do [ -s "$CHECK_PIDS" ] && break; sleep 0.1; done
  kill -s "$sig" "$gpid"; { wait "$gpid"; } 2>/dev/null; grc=$?
  out="$(none_alive "$CHECK_PIDS")" && sleep 3 && [ ! -e "$REPO/late.txt" ] && [ -s "$CHECK_PIDS" ] \
    && [ "$grc" -eq $((128 + $(kill -l "$sig"))) ] \
    && ok "gate.sh stopped by SIG$sig mid-check: it kills the check, writes nothing more in the tree, and dies of SIG$sig" \
    || bad "SIG$sig" "rc=$grc $out $(ls "$REPO") $(cat "$WORK/gate.out")"
  rm -f "$REPO/late.txt"
done
: > "$CHECK_PIDS"
lock; echo "# change" >> "$REPO/calc.py"
(cd "$REPO" && exec nohup bash "$SCRIPTS/gate.sh") > "$WORK/gate.out" 2>&1 &
gpid=$!
for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do [ -s "$CHECK_PIDS" ] && break; sleep 0.1; done
kill -s HUP "$gpid"; { wait "$gpid"; } 2>/dev/null; grc=$?
[ "$grc" -eq 0 ] && [ "$(tail -n 1 "$WORK/gate.out" | cut -d' ' -f1-3)" = "GATE pass round=1" ] \
  && [ "$(gate_json 1 written_by_checks)" = '["late.txt"]' ] \
  && ok "under nohup, a SIGHUP mid-check stays ignored: the check finishes and the gate passes" || bad "nohup" "rc=$grc $(cat "$WORK/gate.out")"
rm -f "$REPO/late.txt"
export REVIEW_LOOP_CHECK_TIMEOUT=0
lock; echo "# change" >> "$REPO/calc.py"; gate
unset REVIEW_LOOP_CHECK_TIMEOUT
[ "$RC" -eq 2 ] && [ "$LAST" = "GATE fail reason=usage" ] && [ ! -e "$RUN/round-1" ] \
  && ok "REVIEW_LOOP_CHECK_TIMEOUT=0, with a check to run → GATE fail reason=usage" || bad "bad timeout" "rc=$RC $OUT"
python3 - "$SCRIPTS" <<'PY2' && ok "with REVIEW_LOOP_CHECK_TIMEOUT unset or empty the limit is 600 seconds, and a value it gives is used" || bad "default limit" "check_timeout() differs"
import os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import review_loop as r
os.environ.pop("REVIEW_LOOP_CHECK_TIMEOUT", None)
assert r.DEFAULT_CHECK_TIMEOUT == 600 and r.check_timeout() == 600, r.check_timeout()
os.environ["REVIEW_LOOP_CHECK_TIMEOUT"] = ""
assert r.check_timeout() == 600, r.check_timeout()
os.environ["REVIEW_LOOP_CHECK_TIMEOUT"] = "45"
assert r.check_timeout() == 45, r.check_timeout()
PY2
printf 'echo hi\n' > "$REPO/not-executable.sh"
put_checks 'three: exit 3\nmissing: no-such-command-for-review-loop\nnoexec: ./not-executable.sh\nok: true\n'
lock; echo "# change" >> "$REPO/calc.py"; gate
[ "$RC" -ne 0 ] && [ "$(details)" = "$(printf '%s\n' 'check three exit 3' 'check missing unavailable exit 127' 'check noexec unavailable exit 126')" ] \
  && last_is "REVIEW-LOOP BLOCKED round=0 reason=checks-unavailable" && no_prompt \
  && ok "a check that can't be run, exit 127 or 126: check <name> unavailable exit <n>, every line, then REVIEW-LOOP BLOCKED reason=checks-unavailable" \
  || bad "unavailable" "rc=$RC $OUT"
term="$LAST"; git -C "$REPO" checkout -q -- .; gate
[ "$RC" -ne 0 ] && [ "$LAST" = "$term" ] && ok "it's terminal: gate.sh prints it again" || bad "terminal" "rc=$RC $OUT"
run verify.sh
last_is "REVIEW-LOOP NO-PASS state=blocked" && ok "and verify.sh says NO-PASS state=blocked" || bad "verify blocked" "$OUT"

echo "every check runs"
new_repo "$WORK/every repo"
put_checks 'first: exit 1\nfine: true\nsecond: exit 2\nlast: echo ran >> "$CHECK_MARKS"\n'
rm -f "$CHECK_MARKS"
lock; echo "# change" >> "$REPO/calc.py"; gate
[ "$RC" -ne 0 ] && [ "$(details)" = "$(printf '%s\n' 'check first exit 1' 'check second exit 2')" ] \
  && [ "$LAST" = "GATE fail reason=checks findings=2" ] && [ "$(marks)" = 1 ] \
  && ok "two failing checks: both reported, in order, findings=2, and the checks after them still run" || bad "two" "rc=$RC marks=$(marks) $OUT"

echo "what a check's log and gate.json hold"
new_repo "$WORK/log repo"
mkdir -p "$REPO/.agents/review-loop"
cat > "$REPO/.agents/review-loop/checks.txt" <<'EOF'
talk: echo to-stdout; echo to-stderr >&2; printf 'bad byte \377\n'; for i in $(seq 1 30); do echo "line $i"; done
where: pwd
stdin: if read -r x; then echo got-input; else echo no-input; fi
shell: [[ -n $BASH_VERSION ]] && echo "bash $BASH_VERSION"
EOF
commit_all "talk"
lock; echo "# change" >> "$REPO/calc.py"
# gate.sh gets a stdin with data, so the stdin check below reads it unless
# the gate closes the checks' stdin.
OUT="$(cd "$REPO/tests" && printf 'input\n' | bash "$SCRIPTS/gate.sh" 2>&1)"; RC=$?
L="$RUN/round-1/checks"
[ "$RC" -eq 0 ] && grep -qx to-stdout "$L/talk.log" && grep -qx to-stderr "$L/talk.log" \
  && ok "the log holds the check's stdout and stderr" || bad "log" "rc=$RC $OUT $(cat "$L/talk.log")"
[ "$(cat "$L/where.log")" = "$(cd "$REPO" && git rev-parse --show-toplevel)" ] \
  && ok "it runs from the repo's top level, wherever gate.sh was run from" || bad "where" "$(cat "$L/where.log")"
[ "$(cat "$L/stdin.log")" = no-input ] && ok "with stdin closed, though gate.sh's own has data" || bad "stdin" "$(cat "$L/stdin.log")"
case "$(cat "$L/shell.log")" in "bash "?*) ok "with bash -c: a check written for bash, [[ … ]] here, runs as written" ;; *) bad "bash -c" "$(cat "$L/shell.log")" ;; esac
python3 - "$RUN/round-1/gate.json" <<'PY' && ok "gate.json holds its name, command, exit status, seconds and last 20 lines, as UTF-8" || bad "gate.json" "$(cat "$RUN/round-1/gate.json")"
import json, sys
g = json.load(open(sys.argv[1], encoding="utf-8"))
t = g["checks"][0]
assert t["name"] == "talk" and t["command"].startswith("echo to-stdout; echo to-stderr >&2;"), t
assert t["exit"] == 0 and t["outcome"] == "pass" and isinstance(t["seconds"], (int, float)) and t["seconds"] >= 0, t
assert t["tail"] == ["line %d" % i for i in range(11, 31)], t["tail"]
assert [c["name"] for c in g["checks"]] == ["talk", "where", "stdin", "shell"], g["checks"]
PY

echo "three checks failures in a row"
new_repo "$WORK/three repo"
put_checks 'test: ! grep -q BUG calc.py\n'
lock
echo "# BUG" >> "$REPO/calc.py"
gate; [ "$LAST" = "GATE fail reason=checks findings=1" ] && ok "first: GATE fail reason=checks" || bad "first" "$OUT"
gate; [ "$LAST" = "GATE fail reason=checks findings=1" ] && ok "second: GATE fail reason=checks" || bad "second" "$OUT"
gate
[ "$RC" -ne 0 ] && [ "$(details)" = "check test exit 1" ] && [ "$LAST" = "REVIEW-LOOP STOPPED round=0 reason=checks" ] \
  && ok "third: the check line, then REVIEW-LOOP STOPPED reason=checks" || bad "third" "rc=$RC $OUT"
lock; gate; gate
sed -i.bak 's/# BUG/# fixed/' "$REPO/calc.py" && rm "$REPO/calc.py.bak"; gate
case "$GATED" in "GATE pass round=1 "*) ok "two failures, then a pass" ;; *) bad "pass between" "$OUT" ;; esac
echo "# BUG" >> "$REPO/calc.py"; gate
[ "$LAST" = "GATE fail reason=checks findings=1" ] && ok "a pass resets the count: the next failure is GATE fail, not STOPPED" || bad "reset" "$OUT"
git -C "$REPO" checkout -q -- .
lock
rm "$REPO/tests/test_calc.py"; gate; gate
git -C "$REPO" checkout -q -- .; echo "# BUG" >> "$REPO/calc.py"; gate
last_is "REVIEW-LOOP STOPPED round=0 reason=checks" \
  && ok "integrity, integrity, then checks: three in a row, and the stop line carries the last one's kind" || bad "mixed checks" "$OUT"
git -C "$REPO" checkout -q -- .
lock
echo "# BUG" >> "$REPO/calc.py"; gate; gate
git -C "$REPO" checkout -q -- .; rm "$REPO/tests/test_calc.py"; gate
last_is "REVIEW-LOOP STOPPED round=0 reason=integrity" \
  && ok "checks, checks, then integrity → reason=integrity" || bad "mixed integrity" "$OUT"
git -C "$REPO" checkout -q -- .
cat > "$REPO/.agents/review-loop/checks.txt" <<'EOF'
slow: sleep 30
EOF
commit_all "slow"
lock; echo "# change" >> "$REPO/calc.py"
export REVIEW_LOOP_CHECK_TIMEOUT=1
gate; gate; gate
unset REVIEW_LOOP_CHECK_TIMEOUT
[ "$(details)" = "check slow timeout 1s" ] && [ "$LAST" = "REVIEW-LOOP STOPPED round=0 reason=checks" ] \
  && ok "a timeout counts toward the three as a failure" || bad "timeouts" "$OUT"

echo "files the checks write"
new_repo "$WORK/writes repo"
put_checks 'gen: echo generated > "out file.txt"; echo ran >> "$CHECK_MARKS"\n'
rm -f "$CHECK_MARKS"
lock; echo "# change" >> "$REPO/calc.py"
f0="$(fp)"; gate; f1="$(fp)"
[ "$RC" -eq 0 ] && [ "$f1" != "$f0" ] && case "$GATED" in "GATE pass round=1 tree=${f1:0:12} "*) true ;; *) false ;; esac \
  && ok "a check that writes an untracked file: the round's tree= is the fingerprint after the checks" || bad "tree after" "rc=$RC $OUT"
[ "$(gate_json 1 tree)" = "$f1" ] && [ "$(gate_json 1 tree_before_checks)" = "$f0" ] && [ "$(gate_json 1 written_by_checks)" = '["out file.txt"]' ] \
  && gate_json 1 changed | grep -qF '{"path": "out file.txt", "status": "untracked"}' \
  && ok "gate.json: that tree, the one before, the file under written_by_checks, and in the changed files" || bad "gate.json" "$(cat "$RUN/round-1/gate.json")"
P="$RUN/round-1/prompt.md"
python3 - "$P" <<'PY' && ok "prompt.md lists it under its own heading, and among the untracked files" || bad "prompt written" "$(cat "$P")"
import sys
p = open(sys.argv[1]).read()
at = p.index("## Written by the checks\n\nThe checks wrote these paths, in this gate or an earlier one of this review, and each is still "
             "as they left it. `.gitignore` doesn't cover them:\n\n- `out file.txt`\n\n")
assert p.index("## Checks the gate ran") < at < p.index("Use the requirement and file list above")
assert "\nout file.txt\n" in p[p.index("Untracked, from"):at]
PY
first="$GATED"; gate
[ "$RC" -eq 0 ] && [ "$GATED" = "$first" ] && [ "$(marks)" = 1 ] \
  && ok "gate.sh again on that tree: the same line, and no check runs a second time" || bad "again" "marks=$(marks) $OUT"
report "Does not meet requirement — out file.txt is left behind"; run verdict.sh
case "$LAST" in "REVIEW-LOOP CONTINUE round=1 "*) ok "the reviewer's fingerprint of that tree matches the round's" ;; *) bad "verdict" "$OUT" ;; esac
rm "$REPO/out file.txt"; gate
[ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP STOPPED round=1 reason=no-change" ] && [ "$(marks)" = 2 ] \
  && ok "only the check's file removed: the checks write it again, the tree is the one round 1 reviewed → no-change" || bad "no-change after" "rc=$RC $OUT"
new_repo "$WORK/writes tracked repo"
put_checks 'touch-it: echo "# by the check" >> calc.py\n'
lock; echo "# change" >> "$REPO/calc.py"; gate
[ "$RC" -eq 0 ] && [ "$(gate_json 1 written_by_checks)" = '["calc.py"]' ] \
  && ok "a check that changes a file the change already changed: it's under written_by_checks" || bad "tracked" "rc=$RC $(gate_json 1 written_by_checks)"
new_repo "$WORK/ignored repo"
printf 'build/\n' > "$REPO/.gitignore"
put_checks 'build: mkdir -p build && echo x > build/out.txt\n'
lock; echo "# change" >> "$REPO/calc.py"
f0="$(fp)"; gate
[ "$RC" -eq 0 ] && [ -f "$REPO/build/out.txt" ] && [ "$(gate_json 1 written_by_checks)" = "[]" ] && [ "$(gate_json 1 tree)" = "$f0" ] \
  && ! grep -q '## Written by the checks' "$RUN/round-1/prompt.md" \
  && ok "a check that writes only paths .gitignore covers: nothing under written_by_checks, the tree unchanged" || bad "ignored" "rc=$RC $OUT"

echo "the integrity gate again, on the tree the checks leave"
new_repo "$WORK/after repo"
printf 'from calc import divide\n\n\ndef test_divides():\n    assert divide(6, 3) == 2\n\n\ndef test_zero():\n    assert divide(0, 3) == 0\n' > "$REPO/tests/test_calc.py"
printf 'def test_other():\n    pass\n' > "$REPO/tests/test_other.py"
printf 'pass\n' > "$REPO/run_tests.py"
put_checks 'test: python3 run_tests.py\n'
# runner <python> — what run_tests.py does, in the change.
runner() { printf '%s\n' "$1" > "$REPO/run_tests.py"; }
drop_zero='p = "tests/test_calc.py"; s = open(p).read(); open(p, "w").write(s.replace("\n\ndef test_zero():\n    assert divide(0, 3) == 0\n", "\n"))'
# after <what> <finding> — the change's runner does <what> when the gate runs
# it: the gate fails on integrity, with that finding after the line saying
# the checks changed the tree, and writes no prompt.
after() {
  lock; echo "# change" >> "$REPO/calc.py"; gate
  [ "$RC" -ne 0 ] && [ "$LAST" = "GATE fail reason=integrity findings=1" ] && no_prompt \
    && [ "$(printf '%s\n' "$OUT" | tail -n 3 | head -n 2)" = "$(printf '%s\n' "gate.sh: the checks changed the tree; the integrity gate, run again on what they left, found:" "$2")" ] \
    && ok "a check whose runner $1 when the gate runs it: $2, GATE fail reason=integrity, no prompt.md" || bad "after: $1" "rc=$RC $OUT"
}
runner "$drop_zero"; after "removes a test function" "removed-test tests/test_calc.py"
[ "$(gate_json 1 findings)" = '[{"allowed": false, "kind": "removed-test", "path": "tests/test_calc.py"}]' ] \
  && [ "$(gate_json 1 gone_tests)" = '[{"name": "test_zero", "path": "tests/test_calc.py"}]' ] \
  && ok "gate.json's findings and gone_tests are the tree the checks left, the one it names" || bad "after record" "$(cat "$RUN/round-1/gate.json")"
git -C "$REPO" checkout -q -- tests; runner 'pass'; gate
case "$GATED" in "GATE pass round=1 "*) ok "the test restored and the runner fixed: the gate passes" ;; *) bad "after fixed" "$OUT" ;; esac
git -C "$REPO" checkout -q -- .
mark="$(printf '%s' '@p|ytest.mark.skip' | sed 's/|//')"
runner "p = 'tests/test_calc.py'; s = open(p).read(); open(p, 'w').write(s.replace('def test_zero', '$mark\ndef test_zero'))"
after "adds a skip marker" "skip-marker tests/test_calc.py"
git -C "$REPO" checkout -q -- .
runner 'import os; os.remove("tests/test_other.py")'
after "deletes a test file" "deleted-test tests/test_other.py"
[ "$(gate_json 1 removed_by_checks)" = '["tests/test_other.py"]' ] && [ "$(gate_json 1 written_by_checks)" = "[]" ] \
  && ok "and gate.json lists the file under removed_by_checks, not written_by_checks" || bad "removed record" "$(cat "$RUN/round-1/gate.json")"
git -C "$REPO" checkout -q -- .
printf 'Retire the zero test.\nreview-loop-allow: tests/test_calc.py\n' > "$WORK/allow-zero.txt"
runner "$drop_zero"; lock --text-file "$WORK/allow-zero.txt"; echo "# change" >> "$REPO/calc.py"; gate
[ "$RC" -eq 0 ] && printf '%s\n' "$OUT" | grep -qx 'allowed removed-test tests/test_calc.py' \
  && case "$GATED" in "GATE pass round=1 "*" allowed=1 "*) true ;; *) false ;; esac \
  && grep -qxF -- '- removed-test `tests/test_calc.py`' "$RUN/round-1/prompt.md" \
  && ok "an allow line covers a finding in the tree the checks left, as any other: allowed=1, and prompt.md lists it" || bad "after allowed" "rc=$RC $OUT"
git -C "$REPO" checkout -q -- .
runner 'p = "tests/test_calc.py"; s = open(p).read(); open(p, "w").write(s.replace("def test_zero(", "def test_zero_numerator("))'
lock; echo "# change" >> "$REPO/calc.py"; gate
[ "$RC" -eq 0 ] && [ "$(gate_json 1 gone_tests)" = '[{"name": "test_zero", "path": "tests/test_calc.py"}]' ] \
  && grep -qF -- '- `test_zero`, in `tests/test_calc.py`' "$RUN/round-1/prompt.md" \
  && ok "a test the checks rename, the count kept: it passes, and gone_tests and prompt.md name it" || bad "after renamed" "rc=$RC $OUT"
git -C "$REPO" checkout -q -- .
printf 'scratch\n' > "$REPO/scratch.txt"
runner 'import os; os.remove("scratch.txt")'
lock; echo "# change" >> "$REPO/calc.py"; gate
[ "$RC" -eq 0 ] && [ "$(gate_json 1 removed_by_checks)" = '["scratch.txt"]' ] && [ "$(gate_json 1 written_by_checks)" = "[]" ] \
  && grep -qxF -- '- `scratch.txt`' "$RUN/round-1/prompt.md" && grep -q '^## Removed by the checks$' "$RUN/round-1/prompt.md" \
  && ! grep -q '^## Written by the checks$' "$RUN/round-1/prompt.md" \
  && ok "a file the checks delete is under removed_by_checks and its own prompt.md heading, not under written" || bad "removed" "rc=$RC $OUT"
git -C "$REPO" checkout -q -- .
runner "$drop_zero"'
raise SystemExit(1)'
lock; echo "# change" >> "$REPO/calc.py"; gate
[ "$LAST" = "GATE fail reason=checks findings=1" ] && ! printf '%s\n' "$OUT" | grep -q '^removed-test ' \
  && ok "a red check that also removes a test: reason=checks" || bad "red and removed" "$OUT"
runner 'pass'; gate
[ "$LAST" = "GATE fail reason=integrity findings=1" ] && printf '%s\n' "$OUT" | grep -qx 'removed-test tests/test_calc.py' \
  && ! printf '%s\n' "$OUT" | grep -q '^gate.sh: the checks changed' \
  && ok "and the next gate's integrity gate, before its checks, finds the test it removed" || bad "next gate" "$OUT"
git -C "$REPO" checkout -q -- .

echo "files the checks wrote in an earlier gate"
new_repo "$WORK/earlier repo"
put_checks 'cov: echo data > coverage.txt\ntest: if grep -q BUG calc.py; then echo failed > failure.log; exit 1; fi\n'
lock; echo "# BUG" >> "$REPO/calc.py"; gate
[ "$LAST" = "GATE fail reason=checks findings=1" ] && [ "$(gate_json 1 written_by_checks)" = '["coverage.txt", "failure.log"]' ] \
  && ok "a failing gate's checks write coverage.txt and failure.log: gate.json names both" || bad "fail" "$OUT $(gate_json 1 written_by_checks)"
sed -i.bak 's/# BUG/# fixed/' "$REPO/calc.py" && rm "$REPO/calc.py.bak"; gate
[ "$RC" -eq 0 ] && [ "$(gate_json 1 written_by_checks)" = '["coverage.txt", "failure.log"]' ] \
  && grep -qxF -- '- `coverage.txt`' "$RUN/round-1/prompt.md" && grep -qxF -- '- `failure.log`' "$RUN/round-1/prompt.md" \
  && ok "fixed, the gate passes and still names both: one rewritten with the same bytes, one its checks didn't touch again" \
  || bad "carried" "rc=$RC $(gate_json 1 written_by_checks) $OUT"
report "Meets requirement, fixes required — failure.log is left behind"; run verdict.sh
rm "$REPO/failure.log"; printf 'stale\n' > "$REPO/coverage.txt"; echo "# more" >> "$REPO/calc.py"; gate
[ "$RC" -eq 0 ] && [ "$(gate_json 2 written_by_checks)" = '["coverage.txt"]' ] && ! grep -qxF -- '- `failure.log`' "$RUN/round-2/prompt.md" \
  && ok "round 2: a file the implementer removed isn't named; one the checks wrote again is" || bad "round 2" "rc=$RC $(gate_json 2 written_by_checks)"
new_repo "$WORK/own run repo"
put_checks 'cov: echo data > coverage.txt\n'
lock; echo "# change" >> "$REPO/calc.py"; echo data > "$REPO/coverage.txt"; touch -t 202001010000 "$REPO/coverage.txt"; gate
[ "$RC" -eq 0 ] && [ "$(gate_json 1 written_by_checks)" = '["coverage.txt"]' ] \
  && ok "a file the implementer's own test run left, rewritten by a check with the same bytes: it's named" || bad "own run" "rc=$RC $(gate_json 1 written_by_checks)"

new_repo "$WORK/earlier removed repo"
put_checks 'test: if grep -q BUG calc.py; then rm -f scratch.txt; exit 1; fi\n'
lock; printf 'scratch\n' > "$REPO/scratch.txt"; echo "# BUG" >> "$REPO/calc.py"; gate
[ "$LAST" = "GATE fail reason=checks findings=1" ] && [ "$(gate_json 1 removed_by_checks)" = '["scratch.txt"]' ] \
  && ok "a failing gate's check removes an untracked scratch.txt: removed_by_checks names it" || bad "removed, failing" "$OUT"
sed -i.bak 's/# BUG/# fixed/' "$REPO/calc.py" && rm "$REPO/calc.py.bak"; gate
[ "$RC" -eq 0 ] && [ "$(gate_json 1 removed_by_checks)" = '["scratch.txt"]' ] && grep -qxF -- '- `scratch.txt`' "$RUN/round-1/prompt.md" \
  && ok "fixed, the gate passes and still names it, though git status no longer lists a file that's gone" || bad "removed, carried" "rc=$RC $OUT"
report "Meets requirement, fixes required — scratch.txt is gone"; run verdict.sh
printf 'scratch\n' > "$REPO/scratch.txt"; echo "# more" >> "$REPO/calc.py"; gate
[ "$RC" -eq 0 ] && [ "$(gate_json 2 removed_by_checks)" = "[]" ] && ! grep -q '^## Removed by the checks$' "$RUN/round-2/prompt.md" \
  && ok "put back, it's no longer named" || bad "removed, put back" "rc=$RC $(gate_json 2 removed_by_checks)"
new_repo "$WORK/written wording repo"
put_checks 'cov: echo data > coverage.txt\n'
lock; echo "# change" >> "$REPO/calc.py"; echo data > "$REPO/coverage.txt"; touch -t 202001010000 "$REPO/coverage.txt"; f0="$(fp)"; gate
[ "$RC" -eq 0 ] && [ "$(gate_json 1 tree)" = "$(gate_json 1 tree_before_checks)" ] && [ "$(gate_json 1 written_by_checks)" = '["coverage.txt"]' ] \
  && contains "$RUN/round-1/prompt.md" "They're part of the tree under review, which passed the integrity gate." \
  && ! grep -q 'ran again' "$RUN/round-1/prompt.md" \
  && ok "a same-bytes rewrite leaves the tree as it was: prompt.md says the tree passed the integrity gate, not that it ran again" \
  || bad "written wording" "rc=$RC $(grep -A4 '## Written by the checks' "$RUN/round-1/prompt.md")"

echo "a malformed list"
new_repo "$WORK/bad repo"
lock
before="$(ls "$REVIEW_LOOP_HOME"/*/ | sort)"; rdir="$(dirname "$RUN")"; cur="$(cat "$rdir/current")"
# malformed <list> <line number> <what the line is> <why>
malformed() {
  put_checks "$1"
  try_lock
  [ "$RC" -ne 0 ] && [ "$LAST" = "LOCK fail reason=bad-checks" ] \
    && printf '%s\n' "$OUT" | grep -qxF "lock.sh: .agents/review-loop/checks.txt at the base, line $2 $4: $3" \
    && ok "$3 → LOCK fail reason=bad-checks, naming line $2" || bad "malformed $3" "rc=$RC $OUT"
}
malformed 'lint npm run lint\n' 1 'lint npm run lint' "isn't <name>: <command>, with a name of letters, digits, - and _"
malformed 'ok: true\n\nbad name: true\n' 3 'bad name: true' "isn't <name>: <command>, with a name of letters, digits, - and _"
malformed '  lint: true\n' 1 '  lint: true' "isn't <name>: <command>, with a name of letters, digits, - and _"
malformed 'li.nt: true\n' 1 'li.nt: true' "isn't <name>: <command>, with a name of letters, digits, - and _"
malformed '# the checks\nlint: true\n' 1 '# the checks' "isn't <name>: <command>, with a name of letters, digits, - and _"
malformed 'lint:\n' 1 'lint:' 'has no command'
malformed 'lint:   \n' 1 'lint:   ' 'has no command'
malformed 'Lint: true\nlint: false\n' 2 'lint: false' 'names a check a line before it does'
[ "$(ls "$REVIEW_LOOP_HOME"/*/ | sort)" = "$before" ] && [ "$(cat "$rdir/current")" = "$cur" ] \
  && ok "none of them creates a run, and the current run stays" || bad "no run" "$(ls "$REVIEW_LOOP_HOME"/*/)"
git -C "$REPO" rm -q .agents/review-loop/checks.txt; mkdir -p "$REPO/.agents/review-loop/checks.txt"
echo x > "$REPO/.agents/review-loop/checks.txt/inside"; commit_all "a directory"
try_lock
[ "$LAST" = "LOCK fail reason=bad-checks" ] && printf '%s\n' "$OUT" | grep -qxF "lock.sh: .agents/review-loop/checks.txt at the base isn't a file" \
  && ok "a directory named checks.txt → bad-checks" || bad "directory" "$OUT"
git -C "$REPO" rm -rq .agents/review-loop/checks.txt; mkdir -p "$REPO/.agents/review-loop"; ln -s ../../checks.real "$REPO/.agents/review-loop/checks.txt"
printf 'lint: true\n' > "$REPO/checks.real"; commit_all "a symlink"
try_lock
[ "$LAST" = "LOCK fail reason=bad-checks" ] && ok "a symlink named checks.txt → bad-checks" || bad "symlink" "$OUT"

echo "a run locked before checks existed"
new_repo "$WORK/older repo"
lock
# Its lock.json as lock.sh wrote it before checks: no checks key. With no
# checks the lock is the same, so only the ledger's row changes.
python3 - "$RUN" <<'PY'
import hashlib, json, os, sys
run = sys.argv[1]
lk = json.load(open(os.path.join(run, "lock.json")))
del lk["checks"]
open(os.path.join(run, "lock.json"), "w").write(json.dumps(lk, indent=2, sort_keys=True) + "\n")
rows = open(os.path.join(run, "ledger.sha256")).read().splitlines()
rows[0] = hashlib.sha256(open(os.path.join(run, "lock.json"), "rb").read()).hexdigest() + "  lock.json"
open(os.path.join(run, "ledger.sha256"), "w").write("\n".join(rows) + "\n")
PY
echo "# change" >> "$REPO/calc.py"
gate
[ "$RC" -eq 0 ] && case "$GATED" in "GATE pass round=1 "*) true ;; *) false ;; esac && [ ! -e "$RUN/round-1/checks" ] \
  && ok "it gates, running no check" || bad "older gate" "rc=$RC $OUT"
report "Meets requirement"; run verdict.sh
case "$LAST" in "REVIEW-LOOP PASS round=1 "*) ok "it records a verdict" ;; *) bad "older verdict" "$OUT" ;; esac
run verify.sh
[ "$RC" -eq 0 ] && case "$LAST" in "REVIEW-LOOP VERIFIED round=1 "*) true ;; *) false ;; esac && ok "and verifies" || bad "older verify" "rc=$RC $OUT"

finish
