#!/usr/bin/env bash
# Tests for skills/review-loop/scripts/verdict.sh: each row of its table, the
# verdict read from the report block's VERDICT: line, the ledger and state it
# records, the reviewer's harness and mode among them, the lock check it shares with gate.sh, and the
# fingerprint staying put through lock, gate and verdict. Offline, in
# throwaway repos.
#
#   bash skills/review-loop/tests/verdict.test.sh
set -uo pipefail
. "$(dirname "$0")/helpers.sh"

echo "SKILL.md"
for form in '${CLAUDE_SKILL_DIR}/scripts/verdict.sh' '$HOME/.agents/skills/review-loop/scripts/verdict.sh'; do
  grep -qF "$form" "$SKILL_DIR/SKILL.md" && ok "SKILL.md runs $form" || bad "SKILL.md runs $form" "not found"
done

# The implementer no longer fetches the requirement, lists the changed files,
# fingerprints the tree, counts rounds, or reads the verdict off a report.
for old in 'gh issue view' 'gh pr view' 'git diff --name-status "$base"' 'Run at most 10 rounds' \
  'The report starts at' 'Take the last line that is' 'bash "${CLAUDE_SKILL_DIR}/scripts/fingerprint.sh"' \
  'review-loop-prompt-<n>.md' 'the latest review-loop verdict is' 'verdict from the last report'; do
  ! grep -qF "$old" "$SKILL_DIR/SKILL.md" && ok "SKILL.md no longer has: $old" || bad "SKILL.md still has" "$old"
done
[ "$(wc -l < "$SKILL_DIR/SKILL.md")" -lt 500 ] && ok "SKILL.md stays under 500 lines" || bad "SKILL.md length" "$(wc -l < "$SKILL_DIR/SKILL.md")"
row="$(grep -F '| [`review-loop`](skills/review-loop/SKILL.md) |' "$SKILL_DIR/../../README.md")"
printf '%s' "$row" | grep -q 'verdict is recorded' && printf '%s' "$row" | grep -q 'verify\.sh' \
  && ok "README.md's review-loop row says the verdict is recorded and verify.sh re-checks it" || bad "README row" "$row"

state() { python3 -c 'import json, sys; v = json.load(open(sys.argv[1]))
for k in sys.argv[2].split("."): v = v[k]
print(v if isinstance(v, str) else json.dumps(v))' "$RUN/state.json" "$1"; }
lock_of() { python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["lock"])' "$RUN/lock.json"; }

# fresh <name> — a new repo and run, with one change gated as round 1.
fresh() {
  new_repo "$WORK/$1"; lock
  echo "# change" >> "$REPO/calc.py"; gate
  TREE="$(fp)"
}

echo "the fingerprint through a whole round"
new_repo "$WORK/fp repo"
echo "# change" >> "$REPO/calc.py"; printf 'new\n' > "$REPO/untracked café.txt"
f0="$(fp)"; s0="$(cd "$REPO" && GIT_OPTIONAL_LOCKS=0 git status --porcelain --ignored)"; g0="$(git_snapshot)"
lock; [ "$(fp)" = "$f0" ] && ok "unchanged by lock.sh" || bad "lock" "$(fp)"
gate; [ "$(fp)" = "$f0" ] && ok "unchanged by gate.sh" || bad "gate" "$(fp)"
report "Meets requirement"; run verdict.sh; [ "$(fp)" = "$f0" ] && ok "unchanged by verdict.sh" || bad "verdict" "$(fp)"
[ "$(cd "$REPO" && GIT_OPTIONAL_LOCKS=0 git status --porcelain --ignored)" = "$s0" ] \
  && ok "nothing new in the working tree, ignored files included" || bad "tree" "$(cd "$REPO" && git status --porcelain --ignored)"
[ "$(git_snapshot)" = "$g0" ] && ok "and no file in .git/ written, the index included" || bad ".git" "$(diff <(echo "$g0") <(git_snapshot))"

echo "each row of the table"
fresh "pass repo"
lock="$(lock_of)"
report "Meets requirement — every claim met"; run verdict.sh
[ "$RC" -eq 0 ] && [ "$LAST" = "REVIEW-LOOP PASS round=1 tree=${TREE:0:12} lock=${lock:0:12} allowed=0 source=agent" ] \
  && ok "Meets requirement → REVIEW-LOOP PASS round tree lock allowed source, exit 0" || bad "pass" "rc=$RC $OUT"
first="$LAST"; run verdict.sh
[ "$RC" -eq 0 ] && [ "$LAST" = "$first" ] && ok "run again, it prints the recorded PASS, exit 0" || bad "again" "rc=$RC $OUT"
echo "# edited after the pass" >> "$REPO/calc.py"; run verdict.sh
[ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP STALE round=1" ] \
  && ok "the tree edited after the pass → REVIEW-LOOP STALE round=1, non-zero, not the PASS again" || bad "stale after pass" "rc=$RC $OUT"
git -C "$REPO" checkout -q -- calc.py; echo "# change" >> "$REPO/calc.py"; run verdict.sh
[ "$RC" -eq 0 ] && [ "$LAST" = "$first" ] && ok "the edit undone → the PASS again" || bad "pass again" "rc=$RC $OUT"

for v in "Meets requirement, fixes required — the test run leaves a file" "Does not meet requirement — not covered"; do
  fresh "continue ${v%% —*}"
  report "$v"; run verdict.sh
  want="REVIEW-LOOP CONTINUE round=1 verdict=\"${v%% —*}\""
  [ "$RC" -ne 0 ] && [ "$LAST" = "$want" ] && ok "${v%% —*} → $want, non-zero" || bad "continue $v" "rc=$RC $OUT"
  run verdict.sh
  [ "$RC" -ne 0 ] && [ "$LAST" = "$want" ] && ok "run again, it prints the recorded line" || bad "again" "rc=$RC $OUT"
done
fresh "reason repo 1"
report "Does not meet requirement — claim 4 is not covered, so this is not Meets requirement yet"; run verdict.sh
[ "$LAST" = 'REVIEW-LOOP CONTINUE round=1 verdict="Does not meet requirement"' ] \
  && ok "a reason naming Meets requirement is still CONTINUE" || bad "reason meets" "$OUT"
fresh "reason repo 2"
report "Meets requirement, fixes required — Meets requirement once the stray cache file is gone"; run verdict.sh
[ "$LAST" = 'REVIEW-LOOP CONTINUE round=1 verdict="Meets requirement, fixes required"' ] \
  && ok "fixes required, with a reason that says Meets requirement, is still CONTINUE" || bad "reason fixes" "$OUT"
fresh "reason repo 3"
report "Does not meet requirement: a | in the reason"; run verdict.sh
[ "$LAST" = 'REVIEW-LOOP CONTINUE round=1 verdict="Does not meet requirement"' ] \
  && ok "a | in the reason, after a colon, is fine" || bad "reason pipe" "$OUT"
fresh "reason repo 4"
report "Does not meet requirement — the new test fails; nothing here is Cannot determine"; run verdict.sh
[ "$LAST" = 'REVIEW-LOOP CONTINUE round=1 verdict="Does not meet requirement"' ] \
  && ok "a reason naming Cannot determine is still CONTINUE" || bad "reason cannot" "$OUT"

fresh "fixes repo"
for v in "Meets requirement, fixes required" "**Meets requirement, fixes required**" "Meets requirement, fixes required: one" \
  "**Meets requirement**, fixes required — a cache file left behind" "_Meets requirement_, fixes required" "Meets *requirement, fixes* required"; do
  report "$v"; run verdict.sh
  case "$LAST" in "REVIEW-LOOP CONTINUE "*) ok "\"$v\" is never read as Meets requirement" ;; *) bad "fixes required $v" "$LAST" ;; esac
  echo "# again $v" >> "$REPO/calc.py"; gate
done

for v in "Meets requirement. The skill, its prompt file and its tests are all in place." "**Meets requirement.** Every claim is met" \
  "Meets requirement.  Two spaces, then the reason"; do
  fresh "full stop ${v:0:24}"
  report "$v"; run verdict.sh
  case "$LAST" in "REVIEW-LOOP PASS round=1 "*) ok "\"$v\" → PASS: a full stop, a space, then the reason" ;; *) bad "full stop $v" "$WROTE / $OUT" ;; esac
done
fresh "full stop continue"
report "Does not meet requirement. Claim 3 has no test."; run verdict.sh
[ "$LAST" = 'REVIEW-LOOP CONTINUE round=1 verdict="Does not meet requirement"' ] \
  && ok "Does not meet requirement. <sentence> → CONTINUE" || bad "full stop continue" "$OUT"

fresh "blocked repo"
report "Cannot determine — acme_numerics isn't installed"; run verdict.sh
[ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP BLOCKED round=1 reason=cannot-determine" ] \
  && ok "Cannot determine → REVIEW-LOOP BLOCKED reason=cannot-determine, non-zero" || bad "blocked" "rc=$RC $OUT"

fresh "report tree repo"
report "Meets requirement" "$(printf '%064d' 0)"; run verdict.sh
[ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP STOPPED round=1 reason=tree-changed" ] \
  && ok "the report's Tree: isn't the gate's → STOPPED reason=tree-changed" || bad "report tree" "rc=$RC $OUT"
fresh "current tree repo"
report "Meets requirement"; echo "# the reviewer wrote this" >> "$REPO/calc.py"; run verdict.sh
[ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP STOPPED round=1 reason=tree-changed" ] \
  && ok "the tree changed after the gate → STOPPED reason=tree-changed, even on Meets requirement" || bad "current tree" "rc=$RC $OUT"
fresh "untracked repo"
report "Meets requirement"; echo "cache" > "$REPO/.pytest_cache_left_behind"; run verdict.sh
[ "$LAST" = "REVIEW-LOOP STOPPED round=1 reason=tree-changed" ] \
  && ok "a new untracked file after the gate → tree-changed" || bad "untracked" "$OUT"

echo "errors record nothing"
fresh "error repo"
ledger0="$(cat "$RUN/ledger.sha256")"; state0="$(cat "$RUN/state.json")"
run verdict.sh
[ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP ERROR reason=no-report" ] && ok "no report.md → ERROR reason=no-report" || bad "no report" "rc=$RC $OUT"
bad_report() {
  printf '%b' "$2" | sed "s/@TREE@/$TREE/" > "$RUN/round-1/report.md"; run verdict.sh
  [ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP ERROR reason=bad-report" ] && ok "$1 → ERROR reason=bad-report" || bad "bad report: $1" "rc=$RC $OUT"
}
bad_report "no verdict heading" 'Meets requirement\nTree: @TREE@\n'
bad_report "### Verdict, not ## Verdict" '### Verdict\nMeets requirement\nTree: @TREE@\n'
bad_report "an unknown verdict" '## Verdict\nLooks good to me\nTree: @TREE@\n'
bad_report "Meets requirements, a word longer" '## Verdict\nMeets requirements\nTree: @TREE@\n'
bad_report "Meets requirement, but…" '## Verdict\nMeets requirement, but with a caveat\nTree: @TREE@\n'
bad_report "a heading with no verdict after it" '## Verdict\n\n\n'
bad_report "no Tree: line" '## Verdict\nMeets requirement\n\n## Test runs\n'
bad_report "a Tree: of 63 hex" "## Verdict\nMeets requirement\nTree: ${TREE:1}\n"
bad_report "Tree: before the verdict" "Tree: $TREE\n## Verdict\nMeets requirement\n"
bad_report "the prompt's verdict template, pasted unedited" '## Verdict\nMeets requirement | Meets requirement, fixes required | Does not meet requirement | Cannot determine — one-line reason\nTree: @TREE@\n'
bad_report "two verdicts before the reason" '## Verdict\nMeets requirement or Does not meet requirement — unsure\nTree: @TREE@\n'
bad_report "Meets requirement fixes required, no comma" '## Verdict\nMeets requirement fixes required\nTree: @TREE@\n'
bad_report "Meets requirement (fixes required)" '## Verdict\nMeets requirement (fixes required)\nTree: @TREE@\n'
bad_report "Meets requirement. Fixes required: one" '## Verdict\nMeets requirement. Fixes required: one\nTree: @TREE@\n'
bad_report "Meets requirement; fixes required" '## Verdict\nMeets requirement; fixes required\nTree: @TREE@\n'
[ "$(cat "$RUN/ledger.sha256")" = "$ledger0" ] && [ "$(cat "$RUN/state.json")" = "$state0" ] \
  && ok "no ERROR touched the ledger or state.json" || bad "recorded" "$(cat "$RUN/state.json")"
printf '## Verdict\n\n**Meets requirement** — fine\nTree: `%s`\n\n## Requirement\n- [met] divide(a, 0) raises ValueError\n\nLater, quoting the prompt:\n## Verdict\nDoes not meet requirement\n' "$TREE" \
  | chained >/dev/null
run verdict.sh
case "$LAST" in "REVIEW-LOOP PASS round=1 "*) ok "once the report is in shape, it runs again: the first ## Verdict, the next non-empty line, bold and a backticked Tree: allowed" ;; *) bad "after errors" "$OUT" ;; esac
python3 - "$RUN" <<'PY' && ok "the outcome appends gate.json, prompt.md and report.md's sha256 to the ledger" || bad "ledger" "$(cat "$RUN/ledger.sha256")"
import hashlib, os, sys
run = sys.argv[1]
rows = [l.split("  ", 1) for l in open(os.path.join(run, "ledger.sha256")).read().splitlines()]
want = ["lock.json", "requirement.md"] + ["scripts/" + n for n in ("fingerprint.sh", "gate.sh", "lock.sh", "report.sh",
                                                                   "review_loop.py", "verdict.sh", "verify.sh")]
want += ["round-1/gate.json", "round-1/prompt.md", "round-1/report.md"]
assert [n for _, n in rows] == want, rows
for h, n in rows:
    assert h == hashlib.sha256(open(os.path.join(run, n), "rb").read()).hexdigest(), n
PY
[ "$(state terminal)" = "$LAST" ] && [ "$(state rounds.1.outcome)" = PASS ] && [ "$(state open)" = false ] \
  && ok "and records it in state.json" || bad "state" "$(cat "$RUN/state.json")"

echo "the verdict comes from the report block"
fresh "block repo"
printf '## Verdict\nDoes not meet requirement — the reply says so\nTree: %s\n== test-first-code-review report v1 ==\nVERDICT: Meets requirement\nCLAIM met: divide(a, 0)\nHARNESS: claude-code\n' "$TREE" \
  | (cd "$REPO" && bash "$SCRIPTS/report.sh" >/dev/null 2>&1)
run verdict.sh
case "$LAST" in "REVIEW-LOOP PASS round=1 "*) ok "a block whose VERDICT is Meets requirement → PASS, whatever the reply's own ## Verdict line says" ;; *) bad "block verdict" "$OUT" ;; esac
[ "$(state rounds.1.reviewer_harness)" = claude-code ] && [ "$(state rounds.1.mode)" = subagent ] \
  && ok "the round's record keeps the reviewer's HARNESS and the gate's mode" || bad "harness record" "$(cat "$RUN/state.json")"
fresh "block continue"
printf '## Verdict\nMeets requirement\nTree: %s\n== test-first-code-review report v1 ==\nVERDICT: Does not meet requirement\nHARNESS: unknown\n' "$TREE" \
  | (cd "$REPO" && bash "$SCRIPTS/report.sh" >/dev/null 2>&1)
run verdict.sh
[ "$LAST" = 'REVIEW-LOOP CONTINUE round=1 verdict="Does not meet requirement"' ] \
  && ok "a block whose VERDICT is Does not meet requirement → CONTINUE, though the reply says Meets requirement" || bad "block continue" "$OUT"
fresh "block blocked"
printf 'Tree: %s\n== test-first-code-review report v1 ==\nVERDICT: Cannot determine\nMISSING: acme\nRUN: pip install acme\nHARNESS: codex\n' "$TREE" \
  | (cd "$REPO" && bash "$SCRIPTS/report.sh" >/dev/null 2>&1)
run verdict.sh
[ "$LAST" = "REVIEW-LOOP BLOCKED round=1 reason=cannot-determine" ] && ok "VERDICT: Cannot determine → BLOCKED" || bad "block blocked" "$OUT"

echo "only a report report.sh wrote"
fresh "by hand repo"
reply "Meets requirement" | (cd "$REPO" && bash "$TFCR_REPORT") > "$RUN/round-1/report.md"
ledger0="$(cat "$RUN/ledger.sha256")"; state0="$(cat "$RUN/state.json")"
run verdict.sh
[ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP ERROR reason=no-report" ] \
  && printf '%s\n' "$OUT" | grep -qF "report.sh didn't write $RUN/round-1/report.md" \
  && ok "a well-shaped report.md that report.sh never wrote → ERROR reason=no-report, naming report.sh" || bad "by hand" "rc=$RC $OUT"
[ "$(cat "$RUN/ledger.sha256")" = "$ledger0" ] && [ "$(cat "$RUN/state.json")" = "$state0" ] \
  && ok "and records nothing" || bad "by hand recorded" "$(cat "$RUN/state.json")"
fresh "edited repo"
report "Meets requirement. Fixes required: one"
[ "$WROTE" = "REPORT refused reason=bad-report round=1" ] && [ ! -e "$RUN/round-1/report.md" ] \
  && ok "report.sh refuses Meets requirement. Fixes required: one: test-first-code-review's report.sh refuses it" || bad "refused" "$WROTE"
report "Does not meet requirement — no ValueError"
case "$WROTE" in "REPORT written round=1 "*) ok "report.sh writes the report" ;; *) bad "written" "$WROTE" ;; esac
python3 - "$RUN/round-1/report.md" <<'PY2'
import sys
p = sys.argv[1]
s = open(p).read().replace("Does not meet requirement — no ValueError", "Meets requirement. Every claim met")
open(p, "w").write(s)
PY2
ledger0="$(cat "$RUN/ledger.sha256")"; state0="$(cat "$RUN/state.json")"
run verdict.sh
[ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP ERROR reason=report-changed" ] \
  && printf '%s\n' "$OUT" | grep -qF "$RUN/round-1/report.md changed since report.sh wrote it" \
  && ok "its verdict line edited afterwards, by hand → ERROR reason=report-changed, not a PASS" || bad "edited" "rc=$RC $OUT"
[ "$(cat "$RUN/ledger.sha256")" = "$ledger0" ] && [ "$(cat "$RUN/state.json")" = "$state0" ] \
  && ok "and records nothing" || bad "edited recorded" "$(cat "$RUN/state.json")"
report "Meets requirement. Every claim met"; run verdict.sh
case "$LAST" in "REVIEW-LOOP PASS round=1 "*) ok "the report sent again through report.sh → read: PASS" ;; *) bad "resent" "$OUT" ;; esac
[ "$(state rounds.1.report_sha256)" = "$(python3 -c 'import hashlib, sys; print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest())' "$RUN/round-1/report.md")" ] \
  && ok "the round's record keeps the report's sha256" || bad "report_sha256" "$(cat "$RUN/state.json")"

new_repo "$WORK/no round repo"; lock; run verdict.sh
[ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP ERROR reason=no-open-round" ] && ok "nothing gated yet → ERROR reason=no-open-round" || bad "no round" "rc=$RC $OUT"
echo "# change" >> "$REPO/calc.py"; gate; mv "$RUN/round-1/gate.json" "$WORK/gate.json.aside"
run verdict.sh
[ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP ERROR reason=no-open-round" ] && ok "the open round's gate.json gone → ERROR reason=no-open-round" || bad "gate.json gone" "rc=$RC $OUT"
mv "$RUN/round-1/prompt.md" "$WORK/prompt.md.aside"; gate
[ "$RC" -eq 0 ] && [ -f "$RUN/round-1/gate.json" ] && [ -f "$RUN/round-1/prompt.md" ] && ok "and gate.sh writes the round again" || bad "regate" "rc=$RC $OUT"

echo "the lock"
for f in requirement.md lock.json; do
  fresh "lock $f"
  report "Meets requirement"
  if [ "$f" = lock.json ]; then sed -i.bak 's/"max_rounds": 10/"max_rounds": 99/' "$RUN/lock.json" && rm "$RUN/lock.json.bak"
  else printf 'and one more claim\n' >> "$RUN/requirement.md"; fi
  for s in gate.sh verdict.sh; do
    run "$s"
    [ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP ERROR reason=lock-changed" ] \
      && ok "$f edited → $s prints ERROR reason=lock-changed, non-zero" || bad "$f $s" "rc=$RC $OUT"
  done
done
fresh "lock forged"
python3 - "$RUN" <<'PY'
import hashlib, json, os, sys
run = sys.argv[1]
lock = json.load(open(os.path.join(run, "lock.json")))
lock["allow"] = ["**"]
open(os.path.join(run, "lock.json"), "w").write(json.dumps(lock))
rows = open(os.path.join(run, "ledger.sha256")).read().splitlines()
rows[0] = hashlib.sha256(open(os.path.join(run, "lock.json"), "rb").read()).hexdigest() + "  lock.json"
open(os.path.join(run, "ledger.sha256"), "w").write("\n".join(rows) + "\n")
PY
run gate.sh
[ "$LAST" = "REVIEW-LOOP ERROR reason=lock-changed" ] \
  && ok "an allow-list added to lock.json, ledger updated to match: the lock no longer adds up → lock-changed" || bad "forged" "$OUT"

echo "a state.json the scripts can't read"
bad_state_cases verdict.sh locked open
same_state_cases verdict.sh locked open

finish
