#!/usr/bin/env bash
# Tests for skills/review-loop/scripts/gate.sh: a round opened, the prompt it
# writes, the integrity gate with a test per entry of its three pattern
# lists, the allow-list, and the stop rules. Offline, in throwaway repos.
#
#   bash skills/review-loop/tests/gate.test.sh
set -uo pipefail
. "$(dirname "$0")/helpers.sh"

echo "SKILL.md"
for form in '${CLAUDE_SKILL_DIR}/scripts/gate.sh' '$HOME/.agents/skills/review-loop/scripts/gate.sh'; do
  grep -qF "$form" "$SKILL_DIR/SKILL.md" && ok "SKILL.md runs $form" || bad "SKILL.md runs $form" "not found"
done

gate_json() { python3 -c 'import json, sys; v = json.load(open(sys.argv[1]))
for k in sys.argv[2].split("."): v = v[int(k)] if isinstance(v, list) else v[k]
print(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))' "$RUN/round-$1/gate.json" "$2"; }
# findings — the finding lines gate.sh printed, sorted.
findings() { printf '%s\n' "$OUT" | grep -E '^(allowed )?(deleted-test|skip-marker|ci-config) ' | sort; }
has_finding() { findings | grep -qxF "$1"; }
contains() { python3 -c 'import sys; sys.exit(0 if sys.argv[2].encode() in open(sys.argv[1], "rb").read() else 1)' "$1" "$2"; }
# failed <n> — gate.sh failed on integrity with n findings, wrote no prompt.
failed() { [ "$RC" -ne 0 ] && [ "$LAST" = "GATE fail reason=integrity findings=$1" ] && ! ls "$RUN"/round-*/prompt.md >/dev/null 2>&1; }

echo "a clean change"
new_repo "$WORK/re po"
printf 'divide(a, 0) must raise ValueError("division by zero").\n\nWith `$HOME` and a backslash \\ kept as is.\n' > "$WORK/req.txt"
lock --text-file "$WORK/req.txt"
f0="$(fp)"
gate
[ "$RC" -eq 0 ] && case "$GATED" in "GATE pass round=1 tree=${f0:0:12} prompt=$RUN/round-1/prompt.md report=$RUN/round-1/report.md") true ;; *) false ;; esac \
  && ok "an unchanged tree passes: GATE pass round=1 tree=<fp> prompt=<path> report=<path>" || bad "unchanged" "rc=$RC $OUT"
printf 'def divide(a, b):\n    if b == 0:\n        raise ValueError("division by zero")\n    return a / b\n' > "$REPO/calc.py"
printf 'x = 1\n' > "$REPO/new café.py"
f1="$(fp)"
gate
[ "$RC" -eq 0 ] && case "$GATED" in "GATE pass round=1 tree=${f1:0:12} prompt="*) true ;; *) false ;; esac \
  && ok "the tree changed while round 1 was open: the gate runs again for round 1, on the new tree" || bad "re-gate" "rc=$RC $OUT"
[ -f "$RUN/round-1/gate.json" ] && [ -f "$RUN/round-1/prompt.md" ] && [ ! -e "$RUN/round-1/report.md" ] \
  && ok "writes round-1/gate.json and prompt.md" || bad "files" "$(ls "$RUN/round-1")"
[ "$(gate_json 1 round)" = 1 ] && [ "$(gate_json 1 tree)" = "$f1" ] && [ "$(gate_json 1 head)" = "$(git -C "$REPO" rev-parse HEAD)" ] \
  && [ "$(gate_json 1 base)" = "$(git -C "$REPO" rev-parse HEAD)" ] && [ "$(gate_json 1 lock)" = "$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["lock"])' "$RUN/lock.json")" ] \
  && [ "$(gate_json 1 findings)" = "[]" ] && [[ "$(gate_json 1 time)" =~ ^20[0-9-]{8}T ]] \
  && ok "gate.json holds the round, time, HEAD, full fingerprint, base, lock and findings" || bad "gate.json" "$(cat "$RUN/round-1/gate.json")"
[ "$(gate_json 1 changed)" = '[{"path": "calc.py", "status": "M"}, {"path": "new café.py", "status": "untracked"}]' ] \
  && ok "and the changed files, tracked and untracked" || bad "changed" "$(gate_json 1 changed)"
[ "$(fp)" = "$f1" ] && ok "gate.sh leaves the fingerprint as it was" || bad "fingerprint" "$(fp)"

echo "an open round"
first="$GATED"
gate
[ "$GATED" = "$first" ] && [ "$RC" -eq 0 ] && [ ! -e "$RUN/round-2" ] \
  && ok "gate.sh twice, same tree: the same line, still round 1" || bad "twice" "$OUT"

echo "prompt.md"
P="$RUN/round-1/prompt.md"
[ "$(head -n 1 "$P")" = "/test-first-code-review" ] && ok "--reviewer claude (the default) starts it with /test-first-code-review" || bad "first line" "$(head -n 1 "$P")"
sed -n 3p "$P" | grep -q '^Before anything else, load the test-first-code-review skill (in Claude Code, with the Skill tool) and follow it\.' \
  && ok "then the line that has the reviewer load the skill" || bad "load line" "$(sed -n 3p "$P")"
contains "$P" "$(cat "$WORK/req.txt")" && ok "holds the requirement verbatim" || bad "requirement" "$(cat "$P")"
grep -qx "$(printf 'M\tcalc.py')" "$P" && grep -qx "new café.py" "$P" \
  && ok "lists a changed tracked file and a new untracked one, though the caller named neither" || bad "files" "$(cat "$P")"
# The path as git gives it, symlinks resolved: on macOS, mktemp's /var is
# /private/var.
top="$(cd "$REPO" && git rev-parse --show-toplevel)"
contains "$P" "working tree at $top, uncommitted changes included. This is round 1." && ok "names the tree's absolute path and the round" || bad "tree path" "$(cat "$P")"
contains "$P" "    bash $(python3 -c 'import shlex, sys; print(shlex.quote(sys.argv[1]))' "$SCRIPTS/fingerprint.sh")" \
  && contains "$P" 'Tree: <the sha256 fingerprint.sh printed>' \
  && ok "asks the reviewer to run fingerprint.sh by its absolute path, shell-quoted, and to give Tree: after the verdict" || bad "fingerprint" "$(cat "$P")"
contains "$P" "Your reply is a file: write your complete report to \`$RUN/round-1/report.md\`" && contains "$P" "Outside a temp directory, write nothing anywhere else." \
  && ok "asks for the report in the round's report.md, and nowhere else" || bad "report path" "$(cat "$P")"
contains "$P" "If a tool refuses that write, don't work around it: say so, and the final message is enough." \
  && ok "and, if a tool refuses that write, not to work around it" || bad "refused write" "$(cat "$P")"
contains "$P" "$(printf '## Verdict\nMeets requirement | Meets requirement, fixes required | Does not meet requirement | Cannot determine')" \
  && contains "$P" "Don't download, install or fetch anything to make the tests run" \
  && ok "keeps the instruction block and the verdict format" || bad "instructions" "$(cat "$P")"
! grep -q "implementer's claims" "$P" && ok "no notes, no claims heading" || bad "claims" "$(cat "$P")"
gate --reviewer codex
[ "$(head -n 1 "$P")" = '$test-first-code-review' ] && case "$GATED" in "GATE pass round=1 "*) true ;; *) false ;; esac \
  && ok "--reviewer codex starts it with \$test-first-code-review, still round 1" || bad "codex" "$(head -n 1 "$P") $OUT"
printf -- '- **Fixed** — divide(a, 0) raises ValueError\n- **Disputed** — none\n' > "$WORK/notes.md"
gate --notes "$WORK/notes.md"
python3 - "$P" "$(cat "$WORK/notes.md")" <<'PY' && ok "--notes: its content under the claims heading, then the from-scratch line" || bad "notes" "$(cat "$P")"
import sys
p, notes = open(sys.argv[1]).read(), sys.argv[2]
at = p.index("## The implementer's claims since the last round\n\n" + notes + "\n\nReview again from scratch; don't trust the lists above.")
assert at > p.index("## Changed files") and at < p.index("Use the requirement and file list above")
PY
mkdir -p "$WORK/skill dir" && cp -R "$SCRIPTS" "$WORK/skill dir/scripts"
echo "# one more" >> "$REPO/calc.py"
OUT="$(cd "$REPO" && bash "$WORK/skill dir/scripts/gate.sh" --reviewer claude --notes "$WORK/notes.md" 2>&1)"
contains "$P" "    bash '$WORK/skill dir/scripts/fingerprint.sh'" \
  && ok "a skill dir with a space in its path: the fingerprint command quotes it" || bad "quoted" "$(grep 'bash ' "$P")"
gate --reviewer gemini
[ "$RC" -eq 2 ] && [ "$LAST" = "GATE fail reason=usage" ] && ok "an unknown --reviewer → usage" || bad "usage" "rc=$RC $OUT"

echo "integrity: test files (one per pattern)"
new_repo "$WORK/tests repo"
# Each a test file by one entry of the list; the last five are near misses.
tests_=(test/a.txt tests/data.json __tests__/a.js spec/a.rb "pkg/tests/help ers.py" \
  test_a.py a_test.py a_test.go a.test.js a.spec.ts a_spec.rb ATest.java ATests.cs)
not_tests=(contest.py latest.go testing/a.txt specs/a.rb attest.spec)
for f in "${tests_[@]}" "${not_tests[@]}"; do mkdir -p "$REPO/$(dirname "$f")"; echo "content of $f" > "$REPO/$f"; done
commit_all "tests"
python3 - "$SCRIPTS" "${tests_[@]}" <<'PY' && ok "the list here covers every test-file pattern in the script" || bad "patterns" "the script's lists changed"
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import review_loop as r
assert r.TEST_DIRS == ("test", "tests", "__tests__", "spec"), r.TEST_DIRS
assert r.TEST_NAMES == ("test_*.py", "*_test.py", "*_test.go", "*.test.*", "*.spec.*", "*_spec.rb", "*Test.java", "*Tests.cs"), r.TEST_NAMES
PY
lock
for f in "${tests_[@]}" "${not_tests[@]}"; do rm "$REPO/$f"; done
gate
failed "${#tests_[@]}" && ok "deleting them fails the gate, non-zero, no prompt.md" || bad "failed" "rc=$RC $OUT"
for f in "${tests_[@]}"; do has_finding "deleted-test $f" && ok "deleted-test $f" || bad "deleted-test $f" "$(findings)"; done
for f in "${not_tests[@]}"; do ! findings | grep -qF " $f" && ok "not a test: $f" || bad "not a test $f" "$(findings)"; done

echo "integrity: renames"
(cd "$REPO" && git checkout -q -- . && git mv test_a.py renamed_a.py)
lock; gate
failed 1 && has_finding "deleted-test test_a.py" && ok "a test renamed to a non-test path is a deleted test" || bad "renamed away" "rc=$RC $OUT"
(cd "$REPO" && git mv renamed_a.py test_b.py)
lock; gate
[ "$RC" -eq 0 ] && ok "git mv to another test path passes" || bad "git mv test" "rc=$RC $OUT"
(cd "$REPO" && git reset -q --hard && mv a_test.go b_test.go && echo "and an edit" >> b_test.go)
lock; gate
[ "$RC" -eq 0 ] && ok "mv to another test path, edited and untracked, passes" || bad "mv test" "rc=$RC $OUT"
# A test deleted beside a new one that shares only its imports and runner
# boilerplate: that's a deleted test, not a move.
legacy='import math\nimport unittest\n\nfrom calc import divide\n\n\nclass LegacyTest(unittest.TestCase):\n    def test_zero_is_infinite(self):\n        self.assertEqual(divide(1, 0), math.inf)\n\n\nif __name__ == "__main__":\n    unittest.main()\n'
fresh='import unittest\n\nfrom calc import divide\n\n\nclass ZeroTest(unittest.TestCase):\n    def test_zero_raises(self):\n        with self.assertRaises(ValueError):\n            divide(1, 0)\n\n\nif __name__ == "__main__":\n    unittest.main()\n'
(cd "$REPO" && git reset -q --hard && git clean -qfd && printf "$legacy" > test_legacy.py && git add -A && git commit -qm legacy)
lock
(cd "$REPO" && rm test_legacy.py && printf "$fresh" > test_zero.py)
gate
failed 1 && has_finding "deleted-test test_legacy.py" \
  && ok "a test deleted beside a new test file that shares only its boilerplate is a deleted test" || bad "boilerplate" "rc=$RC $OUT"
(cd "$REPO" && git add -A)
lock; gate
failed 1 && has_finding "deleted-test test_legacy.py" && ok "the same, staged" || bad "boilerplate staged" "rc=$RC $OUT"
(cd "$REPO" && git reset -q --hard && git clean -qfd && mv test_legacy.py test_legacy_divide.py \
  && printf '    def test_more(self):\n        pass\n' >> test_legacy_divide.py)
lock; gate
[ "$RC" -eq 0 ] && ok "that test moved by plain mv with a test added still passes" || bad "real move" "rc=$RC $OUT"
(cd "$REPO" && git add -A)
lock; gate
[ "$RC" -eq 0 ] && ok "and the same move staged, as git mv leaves it, passes" || bad "real move staged" "rc=$RC $OUT"
# Rewritten on the way, so it keeps less than 80% of the old test: git still
# pairs it as a rename, at its own 50%, and the gate calls it a deleted test,
# staged or not.
(cd "$REPO" && git reset -q --hard && git clean -qfd && git mv test_legacy.py test_zero.py \
  && sed -i.bak 's/self.assertEqual(divide(1, 0), math.inf)/self.assertTrue(True)/; s/test_zero_is_infinite/test_ok/; s/LegacyTest/OkTest/' test_zero.py \
  && rm test_zero.py.bak)
case "$(git -C "$REPO" diff -M --cached --name-status HEAD)" in R*) true ;; *) false ;; esac \
  && ok "(git pairs the rewrite as a rename)" || bad "git pairing" "$(git -C "$REPO" diff -M --cached --name-status HEAD)"
lock; gate
failed 1 && has_finding "deleted-test test_legacy.py" && ok "a test rewritten under a new name by git mv is a deleted test" || bad "git mv rewrite" "rc=$RC $OUT"
(cd "$REPO" && git reset -q && rm -f test_legacy.py)
lock; gate
failed 1 && has_finding "deleted-test test_legacy.py" && ok "and the same by plain mv" || bad "mv rewrite" "rc=$RC $OUT"
(cd "$REPO" && git reset -q --hard && git clean -qfd)

echo "integrity: skip markers (one per pattern)"
new_repo "$WORK/skip repo"
# Each marker is written with a | after its first character, taken out
# before use, so this file's own lines hold none of them: review-loop's gate
# reads added lines of test files, this one included.
markers=('p|ytest.mark.skip' 'p|ytest.mark.xfail' 'p|ytest.skip(' 'p|ytest.xfail(' 'p|ytest.importorskip(' 'u|nittest.skip' 'u|nittest.expectedFailure' \
  's|kipTest(' 'S|kipTest' 't|.Skip(' 'i|t.skip(' 't|est.skip(' 'd|escribe.skip(' 'i|t.only(' 't|est.only(' \
  'd|escribe.only(' 'f|it(' 'f|describe(' 'x|it(' 'x|test(' 'x|describe(' '@|Disabled' '@|Ignore' '#|[ignore' \
  '@|skip(' '@|skipIf(' '@|skipUnless(' '@|expectedFailure')
python3 - "$SCRIPTS" "${markers[@]}" <<'PY' && ok "the list here is the script's marker list" || bad "markers" "the script's list differs"
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import review_loop as r
assert [m for m, _ in r.SKIP_MARKERS] == [m.replace("|", "", 1) for m in sys.argv[2:]], r.SKIP_MARKERS
PY
i=0
for m in "${markers[@]}"; do i=$((i + 1)); printf 'def test_%d():\n    pass\n' "$i" > "$REPO/tests/test_m$i.py"; done
printf 'def test_x():\n    pass\n' > "$REPO/tests/test_é ü.py"
printf 'import sys\n' > "$REPO/tests/test_controls.py"
printf 'def helper():\n    pass\n' > "$REPO/helper.py"
mark="$(printf '%s' '@p|ytest.mark.skip' | sed 's/|//')"
printf '%s\ndef test_old():\n    pass\n' "$mark" > "$REPO/tests/test_old.py"
commit_all "test files"
lock
i=0
for m in "${markers[@]}"; do i=$((i + 1)); printf '    %s\n' "${m/|/}" >> "$REPO/tests/test_m$i.py"; done
printf '%s\n' "$mark" >> "$REPO/tests/test_é ü.py"
printf 'sys.exit(1)\nbenefit(x)\nmodel.fit(X, y)\nlatest.only(x)\nnext(it)\nos._exit(0)\nif t.Skipped() {\nit.each(rows)("x", fn)\ntest.each(rows)("y", fn)\n' >> "$REPO/tests/test_controls.py"
printf '%s\n' "$mark" >> "$REPO/helper.py"
printf 'def test_new():\n    assert True\n' >> "$REPO/tests/test_old.py"
printf 'def test_untracked():\n    pass\n%s\n' "$(printf '%s' 'x|it(' | sed 's/|//')" > "$REPO/tests/test_new_untracked.py"
gate
failed $((${#markers[@]} + 2)) && ok "an added marker in a test file fails the gate, non-zero, no prompt.md" || bad "failed" "rc=$RC $OUT"
i=0
for m in "${markers[@]}"; do
  i=$((i + 1)); has_finding "skip-marker tests/test_m$i.py" && ok "skip-marker: ${m/|/}" || bad "skip-marker ${m/|/}" "$(findings)"
done
has_finding "skip-marker tests/test_é ü.py" && ok "a test file named with a space and non-ASCII" || bad "odd name" "$(findings)"
has_finding "skip-marker tests/test_new_untracked.py" && ok "an untracked test file's lines all count as added" || bad "untracked" "$(findings)"
! findings | grep -q test_controls && ok "near misses are no markers: sys.exit(, benefit(, model.fit(, latest.only(, t.Skipped(), it.each(" || bad "near misses" "$(findings)"
! findings | grep -q helper.py && ok "a marker outside a test file isn't a finding" || bad "helper" "$(findings)"
! findings | grep -q test_old.py && ok "a marker the base already had, in a test file edited elsewhere, isn't added" || bad "old marker" "$(findings)"
(cd "$REPO" && git checkout -q -- . && git clean -qfd)
printf 'def test_more():\n    assert divide(1, 1) == 1\n' >> "$REPO/tests/test_calc.py"
lock; gate
[ "$RC" -eq 0 ] && case "$GATED" in "GATE pass round=1 "*) true ;; *) false ;; esac \
  && ok "a modified test file with no skip marker passes" || bad "modified test" "rc=$RC $OUT"
# Other spellings of the same markers, split the same way.
spellings=('pytestmark = p|ytest.mark.skip(reason="legacy")' 'pytest.param(1, 0, marks=p|ytest.mark.xfail),' \
  'item.add_marker(p|ytest.mark.skip(reason="x"))' '@p|ytest.mark.skipif(True, reason="x")' '#|[ignore = "flaky"]' \
  't|.Skipf("later: %d", n)' 't|.SkipNow()' '@|skipIf(True, "legacy")' '@|skipUnless(False, "legacy")' \
  'i|t.skip.each([[1, 0]])("divides", fn)' 't|est.only.each(rows)("x", fn)' 'd|escribe.skip.each(rows)("y", fn)' \
  'x|it.each(rows)("z", fn)' 'f|it.each(rows)("z", fn)' 'd|escribe.only.each(rows)("z", fn)' \
  'i|t.skipIf(isCI)("x", fn)' 'd|escribe.skipIf(cond)("y", fn)' 'i|t.runIf(cond)("x", fn)' \
  't|est.concurrent.skip("x", fn)' 't|est.concurrent.only("x", fn)' 'i|t.skip.each`a | b`("x", fn)' 'x|it.each`a`("x", fn)')
(cd "$REPO" && git checkout -q -- . && git clean -qfd)
i=0
for s in "${spellings[@]}"; do i=$((i + 1)); printf 'def test_%d():\n    pass\n' "$i" > "$REPO/tests/test_s$i.py"; done
commit_all "more test files"
lock
i=0
for s in "${spellings[@]}"; do i=$((i + 1)); printf '%s\n' "${s/|/}" >> "$REPO/tests/test_s$i.py"; done
gate
failed "${#spellings[@]}" && ok "other spellings of listed markers fail the gate too" || bad "spellings" "rc=$RC $OUT"
i=0
for s in "${spellings[@]}"; do
  i=$((i + 1)); has_finding "skip-marker tests/test_s$i.py" && ok "skip-marker: ${s/|/}" || bad "spelling ${s/|/}" "$(findings)"
done
(cd "$REPO" && git checkout -q -- . && git clean -qfd)
(cd "$REPO" && git checkout -q -- . && mv tests/test_old.py tests/test_moved.py && printf 'def test_more():\n    pass\n' >> tests/test_moved.py)
lock; gate
[ "$RC" -eq 0 ] && ! findings | grep -q test_moved \
  && ok "a test moved by plain mv, edited, with a marker the base already had: no line added skips, so it passes" || bad "moved with marker" "rc=$RC $OUT"
printf '%s\n' "$mark" >> "$REPO/tests/test_moved.py"
lock; gate
failed 1 && has_finding "skip-marker tests/test_moved.py" && ok "a marker added to it on the way fails" || bad "moved, marker added" "rc=$RC $OUT"
(cd "$REPO" && git add -A)
lock; gate
failed 1 && has_finding "skip-marker tests/test_moved.py" && ok "the same, staged, fails too" || bad "moved, staged" "rc=$RC $OUT"
(cd "$REPO" && git reset -q --hard && git clean -qfd)

echo "integrity: CI configuration (one per pattern)"
new_repo "$WORK/ci repo"
mkdir -p "$REPO/.github/workflows" && echo "on: push" > "$REPO/.github/workflows/test.yml"
echo "notes" > "$REPO/.github/CODEOWNERS"
commit_all "ci"
python3 - "$SCRIPTS" <<'PY' && ok "the list here is the script's CI list" || bad "ci list" "the script's list differs"
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import review_loop as r
assert r.CI_PATHS == (".github/workflows/**", ".gitlab-ci.yml", ".circleci/**", ".buildkite/**",
                      "azure-pipelines.yml", "bitbucket-pipelines.yml", "Jenkinsfile"), r.CI_PATHS
PY
lock
ci=(.github/workflows/ci.yml .gitlab-ci.yml .circleci/config.yml .buildkite/pipeline.yml azure-pipelines.yml bitbucket-pipelines.yml Jenkinsfile)
not_ci=(.github/workflows-notes.md docs/Jenkinsfile.md .github/CODEOWNERS)
for f in "${ci[@]}" "${not_ci[@]}"; do mkdir -p "$REPO/$(dirname "$f")"; echo x >> "$REPO/$f"; done
gate
failed "${#ci[@]}" && ok "added CI files fail the gate, non-zero, no prompt.md" || bad "failed" "rc=$RC $OUT"
for f in "${ci[@]}"; do has_finding "ci-config $f" && ok "ci-config $f" || bad "ci-config $f" "$(findings)"; done
for f in "${not_ci[@]}"; do ! findings | grep -qF " $f" && ok "not CI: $f" || bad "not CI $f" "$(findings)"; done
(cd "$REPO" && git checkout -q -- . && git clean -qfd && echo "on: pull_request" > .github/workflows/test.yml)
lock; gate
failed 1 && has_finding "ci-config .github/workflows/test.yml" && ok "a changed CI file fails it" || bad "changed CI" "rc=$RC $OUT"
(cd "$REPO" && git checkout -q -- . && git rm -q .github/workflows/test.yml)
lock; gate
failed 1 && has_finding "ci-config .github/workflows/test.yml" && ok "a removed CI file fails it" || bad "removed CI" "rc=$RC $OUT"

echo "the allow-list"
new_repo "$WORK/allow repo"
printf 'Drop the old test.\nreview-loop-allow: tests/test_calc.py\nreview-loop-allow: :(glob).circleci/**\n' > "$WORK/allow.txt"
lock --text-file "$WORK/allow.txt"
rm "$REPO/tests/test_calc.py"; mkdir -p "$REPO/.circleci" && echo x > "$REPO/.circleci/config.yml"
gate
[ "$RC" -eq 0 ] && case "$GATED" in "GATE pass round=1 "*) true ;; *) false ;; esac \
  && has_finding "allowed deleted-test tests/test_calc.py" && has_finding "allowed ci-config .circleci/config.yml" \
  && ok "findings the locked pathspecs cover pass, and are listed as allowed" || bad "allowed" "rc=$RC $OUT"
[ "$(gate_json 1 findings)" = '[{"allowed": true, "kind": "deleted-test", "path": "tests/test_calc.py"}, {"allowed": true, "kind": "ci-config", "path": ".circleci/config.yml"}]' ] \
  && ok "gate.json records them as allowed" || bad "gate.json" "$(gate_json 1 findings)"
report "Meets requirement"; run verdict.sh
case "$LAST" in "REVIEW-LOOP PASS round=1 "*" allowed=2 source=agent") ok "and PASS counts them: allowed=2" ;; *) bad "allowed=" "$LAST" ;; esac
lock --text-file "$WORK/allow.txt"
echo "on: push" > "$REPO/Jenkinsfile"
gate
failed 1 && has_finding "ci-config Jenkinsfile" && has_finding "allowed deleted-test tests/test_calc.py" \
  && ok "a finding no pathspec covers still fails, beside the allowed ones" || bad "uncovered" "rc=$RC $OUT"

echo "three gate failures in a row"
new_repo "$WORK/three repo"
lock
rm "$REPO/tests/test_calc.py"
gate; failed 1 && ok "first failure: GATE fail" || bad "first" "$OUT"
gate; failed 1 && ok "second failure: GATE fail" || bad "second" "$OUT"
gate
[ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP STOPPED round=0 reason=integrity" ] && has_finding "deleted-test tests/test_calc.py" \
  && ok "third: the finding, then REVIEW-LOOP STOPPED reason=integrity" || bad "third" "rc=$RC $OUT"
git -C "$REPO" checkout -q -- .
gate
[ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP STOPPED round=0 reason=integrity" ] && [ ! -e "$RUN/round-1" ] \
  && ok "once stopped, a fixed tree opens no round: the line again" || bad "after stop" "rc=$RC $OUT"
lock
rm "$REPO/tests/test_calc.py"; gate; gate
git -C "$REPO" checkout -q -- .; gate
case "$GATED" in "GATE pass round=1 "*) true ;; *) false ;; esac && ok "two failures, then a pass" || bad "pass between" "$OUT"
rm "$REPO/tests/test_calc.py"; gate
failed 1 && ok "a pass resets the count: the next failure is GATE fail, not STOPPED" || bad "reset" "rc=$RC $OUT"

echo "no change since a round that didn't pass"
new_repo "$WORK/nochange repo"
lock
round "Does not meet requirement — no test"
[ "$LAST" = 'REVIEW-LOOP CONTINUE round=1 verdict="Does not meet requirement"' ] || bad "round 1" "$LAST"
gate
[ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP STOPPED round=1 reason=no-change" ] && [ ! -e "$RUN/round-2" ] \
  && ok "the tree round 1 reviewed, unchanged → REVIEW-LOOP STOPPED reason=no-change" || bad "no-change" "rc=$RC $OUT"

echo "the round limit"
new_repo "$WORK/limit repo"
lock
for n in 1 2 3 4 5 6 7 8 9 10; do round "Meets requirement, fixes required — a fix"; done
[ "$LAST" = 'REVIEW-LOOP CONTINUE round=10 verdict="Meets requirement, fixes required"' ] && ok "ten rounds run by default" || bad "ten" "$LAST"
echo "# edit" >> "$REPO/calc.py"; gate
[ "$RC" -ne 0 ] && [ "$LAST" = "REVIEW-LOOP STOPPED round=10 reason=max-rounds" ] && [ ! -e "$RUN/round-11" ] \
  && ok "the eleventh → REVIEW-LOOP STOPPED round=10 reason=max-rounds" || bad "max-rounds" "rc=$RC $OUT"
lock --text-file "$WORK/req.txt" --max-rounds 2
round "Does not meet requirement"; round "Does not meet requirement"
echo "# edit" >> "$REPO/calc.py"; gate
[ "$LAST" = "REVIEW-LOOP STOPPED round=2 reason=max-rounds" ] && ok "--max-rounds 2 → stops before round 3" || bad "max 2" "$OUT"

echo "after a terminal line"
for v in "Meets requirement" "Cannot determine — no runner" "tree-changed"; do
  new_repo "$WORK/terminal $v"
  lock
  if [ "$v" = tree-changed ]; then
    echo "# edit" >> "$REPO/calc.py"; gate; report "Meets requirement" "$(printf '%064d' 0)"; run verdict.sh
  else
    round "$v"
  fi
  term="$LAST"
  gate
  [ "$RC" -ne 0 ] && [ "$LAST" = "$term" ] \
    && ok "after ${term%% round=*}, the same tree: gate.sh prints it again" || bad "after $v, same tree" "rc=$RC $term / $OUT"
  echo "# after" >> "$REPO/calc.py"
  gate
  want="$term"; [ "$v" = "Meets requirement" ] && want="REVIEW-LOOP STALE round=1"
  [ "$RC" -ne 0 ] && [ "$LAST" = "$want" ] && [ ! -e "$RUN/round-2" ] && case "$term" in "REVIEW-LOOP "[PBS]*) true ;; *) false ;; esac \
    && ok "after ${term%% round=*} and an edit: gate.sh prints ${want%% round=*}, non-zero, and opens no round" || bad "after $v" "rc=$RC $term / $OUT"
done

finish
