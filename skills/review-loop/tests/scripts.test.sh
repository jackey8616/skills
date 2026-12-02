#!/usr/bin/env bash
# Tests for which scripts judge a review-loop run: the scripts' id
# (gate.sh --version), the copy lock.sh keeps in the run and records in
# lock.json and the ledger, gate.sh and verdict.sh running that copy once
# theirs have changed, wherever the skill sits, gate.sh --check running the
# copy at --base from a copy git tracks in the repo, the scripts copied to
# any directory, and a run locked before any of this. Offline, in throwaway
# repos.
#
#   bash skills/review-loop/tests/scripts.test.sh
set -uo pipefail
. "$(dirname "$0")/helpers.sh"

export TMPDIR="$WORK/tmp dir"
mkdir -p "$TMPDIR"
unset CLAUDE_SKILL_DIR
NAMES="fingerprint.sh gate.sh lock.sh report.sh review_loop.py verdict.sh verify.sh"
has() { printf '%s\n' "$OUT" | grep -qxF "$1"; }
json_at() { python3 -c 'import json, sys; v = json.load(open(sys.argv[1], encoding="utf-8"))
for k in sys.argv[2].split("."): v = v[int(k)] if isinstance(v, list) else v[k]
print(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, sort_keys=True))' "$1" "$2"; }
# copy_scripts <dir> — the seven script files, and nothing else, into <dir>.
copy_scripts() { local f; mkdir -p "$1"; for f in $NAMES; do cp "$SCRIPTS/$f" "$1/"; done; }
# with <dir> <script> [args…] — run from $REPO with the scripts in <dir>.
with() { local d="$1"; shift; local keep="$SCRIPTS"; SCRIPTS="$d"; run "$@"; SCRIPTS="$keep"; }
version() { bash "$1/gate.sh" --version; }
# sabotage <review_loop.py> — the gate passes anything, and a verdict of
# "Does not meet requirement" reads as a pass.
sabotage() {
  python3 - "$1" <<'PY' || bad "sabotage" "an anchor moved"
import sys
p = sys.argv[1]
s = open(p).read()
for old, new in (("def gate_findings(top, base, lk):\n", "def gate_findings(top, base, lk):\n    return tree_changes(top, base) + ([], [])\n"),
                 ('("Does not meet requirement", "CONTINUE")', '("Does not meet requirement", "PASS")')):
    assert s.count(old) == 1, old
    s = s.replace(old, new)
open(p, "w").write(s)
PY
}
ID="$(version "$SCRIPTS")"

echo "gate.sh --version"
[[ "$ID" =~ ^review-loop\ scripts\ [0-9a-f]{12}$ ]] && ok "prints review-loop scripts <12 hex digits>" || bad "version" "$ID"
copy_scripts "$WORK/copy a"; copy_scripts "$WORK/copy b"
[ "$(version "$WORK/copy a")" = "$ID" ] && [ "$(version "$WORK/copy b")" = "$ID" ] \
  && ok "two copies of the same files print the same id" || bad "same id" "$(version "$WORK/copy a")"
for n in $NAMES; do
  copy_scripts "$WORK/changed $n"; printf '\n' >> "$WORK/changed $n/$n"
  [ "$(version "$WORK/changed $n")" != "$ID" ] && ok "a changed $n changes the id" || bad "changed $n" "same"
done

echo "lock.sh copies the scripts into the run"
new_repo "$WORK/lock repo"
lock
id="${ID#review-loop scripts }"
has "lock.sh: review-loop scripts $id, copied to $RUN/scripts; gate.sh and verdict.sh run that copy if theirs change" \
  && ok "lock.sh prints the id and where the copy went" || bad "lock line" "$OUT"
[ "$(json_at "$RUN/lock.json" scripts.id)" = "$id" ] && ok "lock.json records the id" || bad "lock.json" "$(cat "$RUN/lock.json")"
same=1; for n in $NAMES; do cmp -s "$SCRIPTS/$n" "$RUN/scripts/$n" || same=0; grep -q "  scripts/$n\$" "$RUN/ledger.sha256" || same=0; done
[ "$same" = 1 ] && [ "$(ls "$RUN/scripts" | wc -l | tr -d ' ')" = 7 ] \
  && ok "the run holds the seven files byte for byte, report.sh among them, each in the ledger" || bad "copy" "$(ls "$RUN/scripts")"
[ "$(json_at "$RUN/lock.json" scripts.files)" = '["fingerprint.sh", "gate.sh", "lock.sh", "report.sh", "review_loop.py", "verdict.sh", "verify.sh"]' ] \
  && ok "lock.json names the files the copy holds" || bad "files" "$(json_at "$RUN/lock.json" scripts)"
round "Meets requirement"
[ "$(json_at "$RUN/round-1/gate.json" scripts)" = "$id" ] && ok "gate.json records the id" || bad "gate.json" "$(cat "$RUN/round-1/gate.json")"
case "$LAST" in "REVIEW-LOOP PASS round=1 "*) ok "and the run passes" ;; *) bad "pass" "$OUT" ;; esac
run verify.sh
case "$LAST" in "REVIEW-LOOP VERIFIED round=1 "*) ok "verify.sh: VERIFIED" ;; *) bad "verified" "$OUT" ;; esac
printf '# edited\n' >> "$RUN/scripts/review_loop.py"
run verify.sh
[ "$LAST" = "REVIEW-LOOP TAMPERED $RUN/scripts/review_loop.py" ] && [ "$RC" -ne 0 ] \
  && ok "the copy edited → REVIEW-LOOP TAMPERED <its path>" || bad "tampered" "$OUT"

echo "after the lock, the scripts edited to pass anything"
# placement <name> <scripts dir> — lock with the scripts there, sabotage
# them, then a change that must fail the gate, and a verdict that must not
# pass: each time, the locked copy's result.
placement() {
  local name="$1" dir="$2" sid
  sid="$(version "$dir")"; sid="${sid#review-loop scripts }"
  printf 'divide(a, 0) must raise ValueError.\n' > "$WORK/req.txt"
  with "$dir" lock.sh --text-file "$WORK/req.txt"; LOCKED="$LAST"; RUN="$(run_dir)"
  sabotage "$dir/review_loop.py"
  local now; now="$(version "$dir")"; now="${now#review-loop scripts }"
  rm "$REPO/tests/test_calc.py"
  with "$dir" gate.sh
  if has "gate.sh: scripts changed since lock ($now, locked $sid); running the locked copy" \
    && has "deleted-test tests/test_calc.py" && [ "$LAST" = "GATE fail reason=integrity findings=1" ]; then
    ok "$name: gate.sh says the scripts changed, and the locked copy fails the deleted test"
  else bad "$name gate" "$OUT"; fi
  git -C "$REPO" checkout -q -- tests/test_calc.py
  echo "# change" >> "$REPO/calc.py"
  with "$dir" gate.sh; GATED="$LAST"
  OUT="$(printf '## Verdict\nDoes not meet requirement — no ValueError\nTree: %s\n' "$(fp)" | (cd "$REPO" && bash "$dir/report.sh" 2>&1))"
  LAST="$(printf '%s\n' "$OUT" | tail -n 1)"
  if has "report.sh: scripts changed since lock ($now, locked $sid); running the locked copy" \
    && [[ "$LAST" =~ ^REPORT\ written\ round=1\  ]]; then
    ok "$name: report.sh says so too, and the locked copy writes the report"
  else bad "$name report" "$OUT"; fi
  with "$dir" verdict.sh
  if has "verdict.sh: scripts changed since lock ($now, locked $sid); running the locked copy" \
    && [ "$LAST" = 'REVIEW-LOOP CONTINUE round=1 verdict="Does not meet requirement"' ]; then
    ok "$name: verdict.sh says so too, and the locked copy reads the verdict: CONTINUE, not PASS"
  else bad "$name verdict" "$OUT"; fi
}
new_repo "$WORK/outside repo"; copy_scripts "$WORK/outside copy"
placement "a copy outside the repo" "$WORK/outside copy"
new_repo "$WORK/committed repo"; copy_scripts "$REPO/tools/review-loop"; commit_all "commit the skill's scripts"
placement "a copy committed in the repo" "$REPO/tools/review-loop"
new_repo "$WORK/ignored repo"; copy_scripts "$REPO/.agents/skills/review-loop/scripts"
printf '.agents/skills/\n' > "$REPO/.gitignore"; commit_all "ignore installed skills"
placement "a copy in the repo that git ignores" "$REPO/.agents/skills/review-loop/scripts"

echo "gate.sh --check from inside the repo"
new_repo "$WORK/check tracked repo"; copy_scripts "$REPO/tools/rl"; commit_all "commit the scripts"
base="$(git -C "$REPO" rev-parse HEAD)"
sabotage "$REPO/tools/rl/review_loop.py"
now="$(version "$REPO/tools/rl")"; now="${now#review-loop scripts }"
rm "$REPO/tests/test_calc.py"
OUT="$(cd "$REPO" && bash tools/rl/gate.sh --check --base HEAD 2>&1)"; RC=$?; LAST="$(printf '%s\n' "$OUT" | tail -n 1)"
printf '%s\n' "$OUT" | grep -q "^gate.sh: scripts differ from $base ($now, at ${base:0:12} $id); running the copy at ${base:0:12}, from " \
  && has "deleted-test tests/test_calc.py" && [ "$LAST" = "GATE fail mode=check reason=integrity findings=1" ] \
  && ok "a tracked copy that differs from <rev>: it runs the copy at <rev>, says so, and that copy fails the change" || bad "tracked" "$OUT"
[ "$(printf '%s\n' "$OUT" | sed -n 1p)" = "review-loop scripts $now" ] && [ "$(printf '%s\n' "$OUT" | sed -n 3p)" = "review-loop scripts $id" ] \
  && ok "the id of the copy run from, then the id of the copy at <rev>, which runs" || bad "ids" "$OUT"
# The same from a subdirectory, as a CI job's working directory may be.
mkdir -p "$REPO/sub dir"
OUT="$(cd "$REPO/sub dir" && bash ../tools/rl/gate.sh --check --base HEAD 2>&1)"; LAST="$(printf '%s\n' "$OUT" | tail -n 1)"
printf '%s\n' "$OUT" | grep -q "^gate.sh: scripts differ from $base" && ! printf '%s\n' "$OUT" | grep -q "doesn't track" \
  && has "deleted-test tests/test_calc.py" && [ "$LAST" = "GATE fail mode=check reason=integrity findings=1" ] \
  && ok "run from a subdirectory, the tracked copy is still seen as tracked, and the copy at <rev> runs" || bad "subdirectory" "$OUT"
rmdir "$REPO/sub dir"
git -C "$REPO" checkout -q -- tools tests
OUT="$(cd "$REPO" && bash tools/rl/gate.sh --check --base HEAD 2>&1)"; LAST="$(printf '%s\n' "$OUT" | tail -n 1)"
! printf '%s\n' "$OUT" | grep -q "differ from" && [[ "$LAST" =~ ^GATE\ pass\ mode=check ]] \
  && ok "a tracked copy that matches <rev> runs as it is" || bad "matching" "$OUT"
new_repo "$WORK/check ignored repo"; copy_scripts "$REPO/.agents/skills/review-loop/scripts"
printf '.agents/skills/\n' > "$REPO/.gitignore"; commit_all "ignore installed skills"
OUT="$(cd "$REPO" && bash .agents/skills/review-loop/scripts/gate.sh --check --base HEAD 2>&1)"; LAST="$(printf '%s\n' "$OUT" | tail -n 1)"
printf '%s\n' "$OUT" | grep -q "^gate.sh: these scripts sit inside the repo and git doesn't track them, so there's nothing at the base to compare them with" \
  && [[ "$LAST" =~ ^GATE\ pass\ mode=check ]] && ok "an ignored copy in the repo says it can't compare" || bad "ignored" "$OUT"

echo "the scripts copied anywhere"
copy_scripts "$WORK/any where/scripts"
A="$WORK/any where/scripts"
new_repo "$WORK/anywhere repo"
printf 'divide(a, 0) must raise ValueError.\n' > "$WORK/req.txt"
with "$A" lock.sh --text-file "$WORK/req.txt"; LOCKED="$LAST"; RUN="$(run_dir)"
[[ "$LOCKED" =~ ^LOCK\  ]] && ok "lock.sh runs from the copy, with CLAUDE_SKILL_DIR unset" || bad "lock" "$OUT"
echo "# change" >> "$REPO/calc.py"
with "$A" gate.sh; GATED="$LAST"
[[ "$GATED" =~ ^GATE\ pass\ round=1\  ]] && grep -qF "$A/fingerprint.sh" "$RUN/round-1/prompt.md" \
  && ok "gate.sh passes, and the prompt's fingerprint command is the copy's" || bad "gate" "$OUT"
report "Meets requirement"
grep -qF "$RUN/scripts/report.sh" "$RUN/round-1/prompt.md" && ! grep -qF "$A/report.sh" "$RUN/round-1/prompt.md" \
  && ok "the prompt's report.sh command is the run's copy" || bad "report command" "$(cat "$RUN/round-1/prompt.md")"
with "$A" verdict.sh
case "$LAST" in "REVIEW-LOOP PASS round=1 "*) ok "verdict.sh records the pass" ;; *) bad "verdict" "$OUT" ;; esac
with "$A" verify.sh
case "$LAST" in "REVIEW-LOOP VERIFIED round=1 "*) ok "verify.sh verifies it" ;; *) bad "verify" "$OUT" ;; esac
with "$A" gate.sh --check --base HEAD
[[ "$LAST" =~ ^GATE\ pass\ mode=check ]] && ok "gate.sh --check passes from the copy" || bad "check" "$OUT"

echo "a run locked before this change"
new_repo "$WORK/older repo"
lock
# The run as a lock.sh from before left it: no scripts key, no protected
# key, no copy, and the ledger's lock.json row to match.
python3 - "$RUN" <<'PY'
import hashlib, json, os, shutil, sys
run = sys.argv[1]
p = os.path.join(run, "lock.json")
lk = json.load(open(p))
del lk["scripts"], lk["protected"]
open(p, "w").write(json.dumps(lk, indent=2, sort_keys=True) + "\n")
shutil.rmtree(os.path.join(run, "scripts"))
rows = []
for row in open(os.path.join(run, "ledger.sha256")).read().splitlines():
    want, name = row.split("  ", 1)
    if name.startswith("scripts/"):
        continue
    rows.append("%s  %s" % (hashlib.sha256(open(os.path.join(run, name), "rb").read()).hexdigest(), name))
open(os.path.join(run, "ledger.sha256"), "w").write("\n".join(rows) + "\n")
PY
copy_scripts "$WORK/later scripts"; printf '\n# a later edit\n' >> "$WORK/later scripts/review_loop.py"
echo "# change" >> "$REPO/calc.py"
with "$WORK/later scripts" gate.sh; GATED="$LAST"
[[ "$GATED" =~ ^GATE\ pass\ round=1\  ]] && ! printf '%s\n' "$OUT" | grep -q "scripts changed" \
  && ok "it still gates, with the scripts as they are: no copy to run" || bad "older gate" "$OUT"
grep -qF "$WORK/later scripts/report.sh" "$RUN/round-1/prompt.md" \
  && ok "its prompt names the report.sh it was gated from: the run has no copy" || bad "older prompt" "$(cat "$RUN/round-1/prompt.md")"
report "Meets requirement"
with "$WORK/later scripts" verdict.sh
case "$LAST" in "REVIEW-LOOP PASS round=1 "*) ok "it records a verdict" ;; *) bad "older verdict" "$OUT" ;; esac
with "$WORK/later scripts" verify.sh
case "$LAST" in "REVIEW-LOOP VERIFIED round=1 "*) ok "and verifies" ;; *) bad "older verify" "$OUT" ;; esac

echo "a run locked before report.sh"
new_repo "$WORK/before report repo"
lock
# The run as a lock.sh from before report.sh left it: six files in the copy,
# no files key, its id over those six, and the ledger to match.
python3 - "$RUN" "$SCRIPTS" <<'PY'
import hashlib, json, os, sys
run, scripts = sys.argv[1], sys.argv[2]
sys.path.insert(0, scripts)
import review_loop as rl
old = rl.SCRIPT_FILES_BEFORE_REPORT
os.remove(os.path.join(run, "scripts", "report.sh"))
p = os.path.join(run, "lock.json")
lk = json.load(open(p))
lk["scripts"] = {"id": rl.dir_scripts_id(os.path.join(run, "scripts"), old), "dir": "scripts"}
open(p, "w").write(json.dumps(lk, indent=2, sort_keys=True) + "\n")
rows = []
for row in open(os.path.join(run, "ledger.sha256")).read().splitlines():
    want, name = row.split("  ", 1)
    if name == "scripts/report.sh":
        continue
    rows.append("%s  %s" % (hashlib.sha256(open(os.path.join(run, name), "rb").read()).hexdigest(), name))
open(os.path.join(run, "ledger.sha256"), "w").write("\n".join(rows) + "\n")
PY
echo "# change" >> "$REPO/calc.py"
gate
[[ "$GATED" =~ ^GATE\ pass\ round=1\  ]] && has "gate.sh: scripts changed since lock (${ID#review-loop scripts }, locked $(json_at "$RUN/lock.json" scripts.id)); running the locked copy" \
  && ok "gate.sh runs the six-file copy that locked it" || bad "before report gate" "$OUT"
report "Meets requirement"
case "$WROTE" in "REPORT written round=1 "*) ok "report.sh, with no copy in the run to run, writes the report as it is" ;; *) bad "before report write" "$WROTE" ;; esac
run verdict.sh
case "$LAST" in "REVIEW-LOOP PASS round=1 "*) ok "the copy's verdict.sh records it" ;; *) bad "before report verdict" "$OUT" ;; esac
run verify.sh
case "$LAST" in "REVIEW-LOOP VERIFIED round=1 "*) ok "and verify.sh verifies the six-file copy" ;; *) bad "before report verify" "$OUT" ;; esac

echo "the wrappers"
python3 - "$SCRIPTS" <<'PY' && ok "gate.sh, verdict.sh and report.sh carry the same picker, and hash as review_loop.py does" || bad "pickers" "differ"
import os, re, sys
d = sys.argv[1]
def pick(n):
    s = open(os.path.join(d, n)).read()
    return re.search(r"<<'PY'\n(.*?)\nPY\n", s, re.S).group(1)
assert pick("gate.sh") == pick("verdict.sh") == pick("report.sh")
names = re.search(r"NAMES = (\(.*?\))", pick("gate.sh")).group(1)
assert names in open(os.path.join(d, "review_loop.py")).read(), names
PY

finish
