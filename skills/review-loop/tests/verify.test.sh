#!/usr/bin/env bash
# Tests for skills/review-loop/scripts/verify.sh: VERIFIED only for a pass on
# the tree that passed, STALE, TAMPERED and NO-PASS otherwise, and no file
# changed by checking. Offline, in throwaway repos.
#
#   bash skills/review-loop/tests/verify.test.sh
set -uo pipefail
. "$(dirname "$0")/helpers.sh"

echo "SKILL.md"
for form in '${CLAUDE_SKILL_DIR}/scripts/verify.sh' '$HOME/.agents/skills/review-loop/scripts/verify.sh'; do
  grep -qF "$form" "$SKILL_DIR/SKILL.md" && ok "SKILL.md runs $form" || bad "SKILL.md runs $form" "not found"
done

# snapshot — every file in the run and the repo's .git, with its sha256 and
# mtime, so a check can show verify.sh changed none.
snapshot() {
  python3 - "$RUN" "$REPO/.git" <<'PY'
import hashlib, os, sys
for top in sys.argv[1:]:
    for d, _, files in sorted(os.walk(top)):
        for f in sorted(files):
            p = os.path.join(d, f)
            print(p, os.stat(p).st_mtime_ns, hashlib.sha256(open(p, "rb").read()).hexdigest())
PY
}
lock_of() { python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["lock"])' "$RUN/lock.json"; }

# passed <name> — a new repo and run whose round 1 passed.
passed() {
  new_repo "$WORK/$1"; lock
  echo "# change" >> "$REPO/calc.py"; printf 'x\n' > "$REPO/new file é.py"
  gate; report "Meets requirement"; run verdict.sh
  TREE="$(fp)"
}

echo "after a pass"
passed "pass repo"
before="$(snapshot)"
run verify.sh
[ "$RC" -eq 0 ] && [ "$LAST" = "REVIEW-LOOP VERIFIED round=1 tree=${TREE:0:12} lock=$(lock_of | cut -c1-12) allowed=0 source=agent" ] \
  && ok "an untouched tree → REVIEW-LOOP VERIFIED round tree lock allowed source, exit 0" || bad "verified" "rc=$RC $OUT"
[ "$(snapshot)" = "$before" ] && ok "verify.sh changed no file in the run or .git/" || bad "changed, first check" "$(diff <(echo "$before") <(snapshot))"
echo "# later" >> "$REPO/calc.py"
run verify.sh
[ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP STALE round=1" ] && ok "a tracked edit since → REVIEW-LOOP STALE round=1, non-zero" || bad "stale" "rc=$RC $OUT"
git -C "$REPO" checkout -q -- calc.py; echo "# change" >> "$REPO/calc.py"
before="$(snapshot)"
run verify.sh; [ "$RC" -eq 0 ] && ok "the edit undone → VERIFIED again" || bad "undone" "rc=$RC $OUT"
printf 'y\n' > "$REPO/another.py"
run verify.sh; [ "$LAST" = "REVIEW-LOOP STALE round=1" ] && ok "a new untracked file → STALE" || bad "stale untracked" "$OUT"
rm "$REPO/another.py"
[ "$(snapshot)" = "$before" ] && ok "still no file changed by verifying" || bad "changed" "$(diff <(echo "$before") <(snapshot))"

echo "a run from before gone_tests"
new_repo "$WORK/older run"; lock
echo "# change" >> "$REPO/calc.py"; gate
# Its gate.json as gate.sh wrote it before it recorded gone_tests, in place
# before verdict.sh records it in the ledger.
python3 - "$RUN/round-1/gate.json" <<'PY'
import json, sys
g = json.load(open(sys.argv[1]))
del g["gone_tests"]
json.dump(g, open(sys.argv[1], "w"), indent=2, sort_keys=True)
PY
report "Meets requirement"; run verdict.sh
run verify.sh
[ "$RC" -eq 0 ] && case "$LAST" in "REVIEW-LOOP VERIFIED round=1 "*" allowed=0 source=agent") true ;; *) false ;; esac \
  && ok "a gate.json with no gone_tests still verifies" || bad "older run" "rc=$RC $OUT"

echo "tampering"
for f in round-1/report.md round-1/gate.json round-1/prompt.md requirement.md lock.json; do
  passed "tamper ${f//\//-}"
  printf ' ' >> "$RUN/$f"
  run verify.sh
  [ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP TAMPERED $RUN/$f" ] && ok "$f edited → REVIEW-LOOP TAMPERED <its path>" || bad "tampered $f" "rc=$RC $OUT"
done
passed "tamper gone"
rm "$RUN/round-1/report.md"; run verify.sh
[ "$LAST" = "REVIEW-LOOP TAMPERED $RUN/round-1/report.md" ] && ok "a recorded file removed → TAMPERED" || bad "gone" "$OUT"
passed "tamper ledger"
rm "$RUN/ledger.sha256"; run verify.sh
[ "$LAST" = "REVIEW-LOOP TAMPERED $RUN/ledger.sha256" ] && ok "the ledger removed → TAMPERED ledger.sha256" || bad "ledger" "$OUT"
# A run that ended in CONTINUE, with state.json rewritten to claim a pass.
new_repo "$WORK/forged"; lock
echo "# change" >> "$REPO/calc.py"; gate; report "Does not meet requirement"; run verdict.sh
python3 - "$RUN" <<'PY'
import json, os, sys
p = os.path.join(sys.argv[1], "state.json")
s = json.load(open(p))
s["terminal"] = s["last"] = s["last"].replace('CONTINUE round=1 verdict="Does not meet requirement"', "PASS round=1 tree=x lock=y allowed=0 source=agent")
json.dump(s, open(p, "w"))
PY
run verify.sh
[ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP TAMPERED $RUN/state.json" ] \
  && ok "state.json claiming a pass its recorded report doesn't give → TAMPERED state.json" || bad "forged" "rc=$RC $OUT"

echo "no pass"
nopass() {
  run verify.sh
  [ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP NO-PASS state=$1" ] && ok "$2 → REVIEW-LOOP NO-PASS state=$1, non-zero" || bad "no-pass $1" "rc=$RC $OUT"
}
new_repo "$WORK/no pass"; lock; nopass locked "locked, no round yet"
echo "# change" >> "$REPO/calc.py"; gate; nopass open "a round open"
report "Does not meet requirement"; run verdict.sh; nopass continue "ended a round in CONTINUE"
new_repo "$WORK/no pass blocked"; lock; echo "# more" >> "$REPO/calc.py"; gate; report "Cannot determine — no runner"; run verdict.sh
before="$(snapshot)"; nopass blocked "ended in BLOCKED"
printf '%s\n' "$OUT" | grep -qx "REVIEW-LOOP BLOCKED round=1 reason=cannot-determine" && ok "and it shows the line the run ended on" || bad "shows" "$OUT"
[ "$(snapshot)" = "$before" ] && ok "verify.sh changed no file" || bad "changed" "$(diff <(echo "$before") <(snapshot))"
new_repo "$WORK/no pass stopped"; lock; echo "# more" >> "$REPO/calc.py"; gate; report "Meets requirement" "$(printf '%064d' 0)"; run verdict.sh
nopass stopped "ended in STOPPED"

new_repo "$WORK/no run"; run verify.sh
[ "$RC" -ne 0 ] && case "$LAST" in "REVIEW-LOOP ERROR reason=no-run-dir"*) true ;; *) false ;; esac \
  && ok "no run for this repo → ERROR reason=no-run-dir" || bad "no run" "rc=$RC $OUT"

echo "a state.json the scripts can't read"
bad_state_cases verify.sh locked open passed
same_state_cases verify.sh locked open passed

finish
