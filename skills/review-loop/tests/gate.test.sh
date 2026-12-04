#!/usr/bin/env bash
# Tests for skills/review-loop/scripts/gate.sh: a round opened, the prompt it
# writes, the reviewer's mode and the implementer's harness it records, the
# integrity gate with a test per entry of its pattern lists, the
# allow-list, and the stop rules. The project's checks it runs are
# checks.test.sh's. Offline, in throwaway repos.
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
findings() { printf '%s\n' "$OUT" | grep -E '^(allowed )?(deleted-test|removed-test|skip-marker|ci-config|test-config|gate-config) ' | sort; }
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
[ "$RC" -eq 0 ] && case "$GATED" in "GATE pass round=1 tree=${f0:0:12} allowed=0 source=agent prompt=$RUN/round-1/prompt.md report=$RUN/round-1/report.md") true ;; *) false ;; esac \
  && ok "an unchanged tree passes: GATE pass round=1 tree=<fp> allowed=0 source=agent prompt=<path> report=<path>" || bad "unchanged" "rc=$RC $OUT"
printf 'def divide(a, b):\n    if b == 0:\n        raise ValueError("division by zero")\n    return a / b\n' > "$REPO/calc.py"
printf 'x = 1\n' > "$REPO/new café.py"
f1="$(fp)"
gate
[ "$RC" -eq 0 ] && case "$GATED" in "GATE pass round=1 tree=${f1:0:12} allowed=0 source=agent prompt="*) true ;; *) false ;; esac \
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
q() { python3 -c 'import shlex, sys; print(shlex.quote(sys.argv[1]))' "$1"; }
contains "$P" "    bash <test-first-code-review's report.sh> <<'REVIEW_LOOP_REPORT' | bash $(q "$RUN/scripts/report.sh")" \
  && contains "$P" "the path of that skill's scripts/report.sh, as its SKILL.md gives it (section 5)" \
  && contains "$P" "$(printf "    <your complete report>\n    REVIEW_LOOP_REPORT")" \
  && ok "names the report.sh command: the report on a quoted heredoc through test-first-code-review's report.sh, piped into the run's copy by its absolute path, shell-quoted" \
  || bad "report.sh command" "$(cat "$P")"
contains "$P" "Your report goes to \`$RUN/round-1/report.md\`, outside the repo, and report.sh is the only way to write it: never write that file, or a copy of the report, any other way" \
  && contains "$P" "Outside a temp directory, write nothing anywhere else." \
  && ok "says report.sh is the only way to write the round's report.md, and nothing else is written" || bad "only way" "$(cat "$P")"
contains "$P" "Your final message is that status line alone, exactly as report.sh printed it, whether it wrote the report or refused it." \
  && contains "$P" "don't give the report in your final message" \
  && ok "asks for only report.sh's status line as the final message, not the report" || bad "final message" "$(cat "$P")"
! grep -q "If a tool refuses that write" "$P" && ! grep -q "the final message is enough" "$P" \
  && ok "and no longer offers the final message as a fallback for a refused write" || bad "fallback" "$(cat "$P")"
contains "$P" "$(printf '## Verdict\nMeets requirement | Meets requirement, fixes required | Does not meet requirement | Cannot determine')" \
  && contains "$P" "Don't download, install or fetch anything to make the tests run" \
  && ok "keeps the instruction block and the verdict format" || bad "instructions" "$(cat "$P")"
! grep -q "implementer's claims" "$P" && ok "no notes, no claims heading" || bad "claims" "$(cat "$P")"
! grep -q "## Allowed by review-loop-allow" "$P" && ! grep -q "## Tests gone since the base" "$P" \
  && ok "no allow lines, nothing gone: neither heading" || bad "headings" "$(cat "$P")"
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
  test_a.py a_test.py a_test.go a.test.js a.spec.ts a_spec.rb ATest.java ATests.cs conftest.py)
not_tests=(contest.py latest.go testing/a.txt specs/a.rb attest.spec conftest_utils.py)
for f in "${tests_[@]}" "${not_tests[@]}"; do mkdir -p "$REPO/$(dirname "$f")"; echo "content of $f" > "$REPO/$f"; done
commit_all "tests"
python3 - "$SCRIPTS" "${tests_[@]}" <<'PY' && ok "the list here covers every test-file pattern in the script" || bad "patterns" "the script's lists changed"
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import review_loop as r
assert r.TEST_DIRS == ("test", "tests", "__tests__", "spec"), r.TEST_DIRS
assert r.TEST_NAMES == ("test_*.py", "*_test.py", "*_test.go", "*.test.*", "*.spec.*", "*_spec.rb", "*Test.java", "*Tests.cs", "conftest.py"), r.TEST_NAMES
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
  '@|skip(' '@|skipIf(' '@|skipUnless(' '@|expectedFailure' 'c|ollect_ignore' 'c|ollect_ignore_glob' \
  'p|ytest_collection_modifyitems' 'p|ytest_ignore_collect' 'a|dd_marker(')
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
printf 'sys.exit(1)\nbenefit(x)\nmodel.fit(X, y)\nlatest.only(x)\nnext(it)\nos._exit(0)\nif t.Skipped() {\nit.each(rows)("x", fn)\ntest.each(rows)("y", fn)\ncollect_ignored = 1\nmy_collect_ignore = 2\nreadd_marker(x)\n' >> "$REPO/tests/test_controls.py"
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
! findings | grep -q test_controls && ok "near misses are no markers: sys.exit(, benefit(, model.fit(, latest.only(, t.Skipped(), it.each(, collect_ignored, my_collect_ignore, readd_marker(" || bad "near misses" "$(findings)"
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

echo "integrity: removed tests (one per definition)"
new_repo "$WORK/defs repo"
# Each entry of the script's definition list: its label, a test file, one
# definition with {n} for its name, and the name gone_tests gives it. `defs.py write <names…>` writes each
# file with a definition per name; `defs.py gone <name>` prints what
# gone_tests should hold once <name> is renamed in every file.
cat > "$WORK/defs.py" <<'PY'
import json, os, sys
DEFS = [
    ("def test…(", "tests/test_py_def.py", "def test_{n}():\n    pass\n", "test_{n}"),
    ("async def test…(", "tests/test_py_async.py", "async def test_{n}():\n    pass\n", "test_{n}"),
    ("class Test…", "tests/test_py_class.py", "class Test{n}:\n    pass\n", "Test{n}"),
    ("func Test…(", "pkg/a_test.go", "func Test_{n}(t *testing.T) {{}}\n", "Test_{n}"),
    ("func Benchmark…(", "pkg/b_test.go", "func Benchmark_{n}(b *testing.B) {{}}\n", "Benchmark_{n}"),
    ("func Fuzz…(", "pkg/c_test.go", "func Fuzz_{n}(f *testing.F) {{}}\n", "Fuzz_{n}"),
    ("func Example…(", "pkg/d_test.go", "func Example_{n}() {{}}\n", "Example_{n}"),
    ("it(", "web/a.test.js", "it('{n} works', () => {{}})\n", "{n} works"),
    ("it.each(", "web/b.test.ts", "it.each([[1]])('{n} %i', (a) => {{}})\n", "{n} %i"),
    ("test(", "web/c.spec.js", 'test("{n} works", () => {{}})\n', "{n} works"),
    ("test.each(", "web/d.test.tsx", "test.each`a`('{n}', fn)\n", "{n}"),
    ("@Test", "jvm/ATest.java", "  @Test\n  void {n}() {{}}\n", "{n}"),
    ("@ParameterizedTest", "src/test/kotlin/B.kt", "  @ParameterizedTest\n  @ValueSource(ints = [1])\n  fun `{n} works`(x: Int) {{}}\n", "{n} works"),
    ("[Fact]", "cs/ATests.cs", "  [Fact]\n  public void {n}() {{}}\n", "{n}"),
    ("[Theory]", "cs/BTests.cs", "  [Theory]\n  [InlineData(1)]\n  public void {n}(int x) {{}}\n", "{n}"),
    ("[Test]", "cs/CTests.cs", '  [Test, Category("x")]\n  public async Task {n}() {{}}\n', "{n}"),
    ("[TestMethod]", "cs/DTests.cs", "  [TestMethod]\n  public void {n}() {{}}\n", "{n}"),
    ("#[test]", "tests/a.rs", "#[test]\nfn {n}() {{}}\n", "{n}"),
    ("#[tokio::test]", "tests/b.rs", '#[tokio::test(flavor = "multi_thread")]\nasync fn {n}() {{}}\n', "{n}"),
    ("it '…'", "spec/a_spec.rb", "  it '{n} works' do\n  end\n", "{n} works"),
    ('it "…"', "spec/b_spec.rb", '  it "{n} works" do\n  end\n', "{n} works"),
    ("specify", "spec/c_spec.rb", '  specify "{n} works" do\n  end\n', "{n} works"),
    ("def test_…", "test/d_test.rb", "  def test_{n}\n  end\n", "test_{n}"),
]
what, args = sys.argv[1], sys.argv[2:]
if what == "labels":
    sys.dont_write_bytecode = True
    sys.path.insert(0, args[0])
    import review_loop as r
    assert [label for label, _, _, _ in r.TEST_DEFS] == [label for label, _, _, _ in DEFS], [x[0] for x in r.TEST_DEFS]
elif what == "write":
    for _, path, one, _ in DEFS:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w").write("".join(one.format(n=n) for n in args))
elif what == "each":
    for label, path, _, _ in DEFS:
        print("%s\t%s" % (label, path))
elif what == "gone":
    print(json.dumps(sorted(({"name": name.format(n=args[0]), "path": path} for _, path, _, name in DEFS if name),
                            key=lambda g: g["path"]), ensure_ascii=False))
PY
defs() { (cd "$REPO" && python3 "$WORK/defs.py" "$@"); }
defs labels "$SCRIPTS" && ok "the list here is the script's definition list" || bad "definitions" "the script's list differs"
defs write alpha beta; commit_all "two of each"
lock
defs write alpha
gate
n_defs="$(defs each | wc -l | tr -d ' ')"
failed "$n_defs" && ok "one definition fewer in each file fails the gate, non-zero, no prompt.md" || bad "fewer" "rc=$RC $OUT"
while IFS="$(printf '\t')" read -r label path; do
  has_finding "removed-test $path" && ok "removed-test: $label" || bad "removed-test $label" "$(findings)"
done <<EOF
$(defs each)
EOF
defs write alpha gamma
lock; gate
[ "$RC" -eq 0 ] && ok "the same number in each, one renamed: passes" || bad "renamed" "rc=$RC $OUT"
[ "$(gate_json 1 gone_tests)" = "$(defs gone beta)" ] \
  && ok "and gate.json's gone_tests names each renamed one, the .each forms included" || bad "gone_tests" "$(gate_json 1 gone_tests)"
defs write alpha beta gamma
lock; gate
[ "$RC" -eq 0 ] && [ "$(gate_json 1 gone_tests)" = "[]" ] && ok "one more in each passes, with nothing gone" || bad "added" "rc=$RC $OUT"
# A definition on a line that starts as a comment doesn't count, so
# commenting a test out removes it; a Rust attribute's #[ isn't a comment.
(cd "$REPO" && git checkout -q -- . && git clean -qfd)
lock
edit_in() { python3 - "$REPO/$1" "$2" "$3" <<'PY'
import sys
p, old, new = sys.argv[1:]
text = open(p).read()
assert old in text, old
open(p, "w").write(text.replace(old, new, 1))
PY
}
edit_in web/a.test.js "it('beta" "// it('beta"
edit_in spec/a_spec.rb "  it 'beta" "  # it 'beta"
edit_in jvm/ATest.java "  @Test
  void beta" "  // @Test
  void beta"
edit_in cs/ATests.cs "  [Fact]
  public void beta" "  /* [Fact] */
  public void beta"
edit_in web/c.spec.js 'test("beta' ' * test("beta'
gate
failed 5 && has_finding "removed-test web/a.test.js" && has_finding "removed-test spec/a_spec.rb" && has_finding "removed-test jvm/ATest.java" \
  && has_finding "removed-test cs/ATests.cs" && has_finding "removed-test web/c.spec.js" \
  && ok "a test commented out with //, #, /* or * is a removed test" || bad "commented out" "rc=$RC $OUT"
(cd "$REPO" && git checkout -q -- .)
edit_in tests/a.rs "#[test]
fn beta" "#[should_panic] #[test]
fn beta"
lock; gate
[ "$RC" -eq 0 ] && ok "a Rust attribute before #[test] on its line isn't a comment" || bad "attribute line" "rc=$RC $OUT"
(cd "$REPO" && git checkout -q -- .)

echo "integrity: removed tests, JavaScript, Ruby and Go"
new_repo "$WORK/js repo"
mkdir -p "$REPO/web" "$REPO/spec"
printf "it('adds', () => {})\nit('calls test() first', () => {})\nit.each([\n  ['a)', 1], // can't overflow (much\n  /* it's ] fine */ [\"b'\", 2],\n])('doubles %%s', (a) => {})\n" > "$REPO/web/math.test.js"
printf 'package calc\n\nfunc TestZero(t *testing.T) {}\n' > "$REPO/web/calc_test.go"
printf "describe Client do\n  it 'lets you specify a timeout' do\n    expect(1).to eq 1 # specify exact value\n  end\nend\n" > "$REPO/spec/client_spec.rb"
commit_all "js and ruby"
lock
edit_in web/math.test.js "calls test() first" "calls the helper first"
edit_in spec/client_spec.rb "lets you specify a timeout" "lets you set a timeout"
edit_in spec/client_spec.rb " # specify exact value" ""
gate
[ "$RC" -eq 0 ] && ! findings | grep -q . \
  && ok "a title or a trailing comment that says test( or specify isn't a definition: rewording it, or dropping the comment, passes" || bad "titles" "rc=$RC $OUT"
(cd "$REPO" && git checkout -q -- .)
# The .each test swapped for a trivial one: the count holds, gone_tests names it.
python3 - "$REPO/web/math.test.js" <<'PY'
import sys
p = sys.argv[1]
text = open(p).read()
at = text.index("it.each(")
open(p, "w").write(text[:at] + "it('runs', () => { expect(true).toBe(true) })\n")
PY
lock; gate
[ "$RC" -eq 0 ] && [ "$(gate_json 1 gone_tests)" = '[{"name": "doubles %s", "path": "web/math.test.js"}]' ] \
  && ok "an it.each test swapped for a trivial one passes, and gone_tests names it by the string after its table, past comments in the table" || bad "each swapped" "rc=$RC $(gate_json 1 gone_tests)"
(cd "$REPO" && git checkout -q -- .)
lock; edit_in web/calc_test.go "TestZero" "Testzero"; gate
failed 1 && has_finding "removed-test web/calc_test.go" \
  && ok "a Go test renamed to Testzero, which go test doesn't collect, is a removed test" || bad "go lower" "rc=$RC $OUT"
(cd "$REPO" && git checkout -q -- .)
lock; edit_in web/calc_test.go "TestZero" "Test_zero"; gate
[ "$RC" -eq 0 ] && ok "and renamed to Test_zero, which it does, passes" || bad "go underscore" "rc=$RC $OUT"
(cd "$REPO" && git checkout -q -- .)

echo "integrity: removed tests, in a Python test file"
new_repo "$WORK/removed repo"
printf 'from calc import divide\n\n\ndef test_divides():\n    assert divide(6, 3) == 2\n\n\ndef test_zero():\n    assert divide(0, 3) == 0\n' > "$REPO/tests/test_calc.py"
commit_all "two tests"
T="$REPO/tests/test_calc.py"
# edit <old> <new> — replace old, which must be there, with new in $T.
edit() { python3 - "$T" "$1" "$2" <<'PY'
import sys
p, old, new = sys.argv[1:]
text = open(p).read()
assert old in text, old
open(p, "w").write(text.replace(old, new, 1))
PY
}
zero='

def test_zero():
    assert divide(0, 3) == 0
'
# removed <what> <command…> — the change fails the gate with removed-test
# tests/test_calc.py alone, then the file goes back as it was.
removed() {
  local what="$1"; shift
  lock; "$@"; gate
  failed 1 && has_finding "removed-test tests/test_calc.py" && ok "$what fails the gate with removed-test" || bad "$what" "rc=$RC $OUT"
  git -C "$REPO" checkout -q -- .
}
removed "deleting a test function" edit "$zero" ""
removed "renaming it to a name the runner doesn't collect" edit "def test_zero(" "def check_zero("
removed "emptying the file" eval ': > "$T"'
removed "commenting it out" edit "def test_zero(" "# def test_zero("
# passes <what> <command…> — the change passes the gate; the file stays as
# the command left it, for the checks after.
passes() {
  local what="$1"; shift
  git -C "$REPO" checkout -q -- .; git -C "$REPO" clean -qfd
  lock; "$@"; gate
  [ "$RC" -eq 0 ] && ! findings | grep -q . && ok "$what passes" || bad "$what" "rc=$RC $OUT"
}
P_GONE='## Tests gone since the base'
passes "editing a test's body" edit "divide(0, 3) == 0" "divide(0, 5) == 0"
[ "$(gate_json 1 gone_tests)" = "[]" ] && ! grep -qF "$P_GONE" "$RUN/round-1/prompt.md" \
  && ok "with nothing in gone_tests, and no gone heading in prompt.md" || bad "nothing gone" "$(gate_json 1 gone_tests)"
passes "renaming a test to another collected name" edit "def test_zero(" "def test_zero_numerator("
[ "$(gate_json 1 gone_tests)" = '[{"name": "test_zero", "path": "tests/test_calc.py"}]' ] \
  && ok "and gone_tests names the old name" || bad "renamed gone" "$(gate_json 1 gone_tests)"
passes "adding a test" eval 'printf "\n\ndef test_more():\n    assert divide(1, 1) == 1\n" >> "$T"'
passes "deleting one test and adding another in the same file" edit "$zero" '

def test_raises():
    assert divide(1, 1) == 1
'
[ "$(gate_json 1 gone_tests)" = '[{"name": "test_zero", "path": "tests/test_calc.py"}]' ] \
  && ok "and gate.json's gone_tests names the deleted one" || bad "swap gone" "$(gate_json 1 gone_tests)"
python3 - "$RUN/round-1/prompt.md" "$P_GONE" <<'PY' && ok "prompt.md lists it under its own heading, and asks which line of the requirement asks for it" || bad "prompt gone" "$(cat "$RUN/round-1/prompt.md")"
import sys
p, heading = open(sys.argv[1]).read(), sys.argv[2]
at = p.index(heading + "\n\nThese tests were at the base, and no test file in the tree defines them now:\n\n- `test_zero`, in `tests/test_calc.py`\n\n"
              "For each, say which line of the requirement asks for that test to go or change. One no line asks for, "
              "with nothing in the tree that checks what it checked, is an **error** finding.")
assert p.index("## Changed files") < at < p.index("Use the requirement and file list above")
PY
passes "a test deleted from one file and defined in another" eval 'edit "$zero" "
def test_other():
    pass
" && printf "def test_zero():\n    pass\n" > "$REPO/tests/test_more.py"'
[ "$(gate_json 1 gone_tests)" = "[]" ] && ok "isn't gone: a test file in the tree still defines it" || bad "defined elsewhere" "$(gate_json 1 gone_tests)"
git -C "$REPO" checkout -q -- .; git -C "$REPO" clean -qfd

echo "integrity: removed tests, moved"
# Ten tests, so a move that drops one keeps 90% of the lines and is still
# the same file, by the 80% rule.
python3 -c 'import sys; sys.stdout.write("from calc import divide\n" + "".join("\n\ndef test_d%d():\n    assert divide(%d, 1) == %d\n" % (i, i, i) for i in range(10)))' > "$T"
printf 'from calc import divide\n\n\ndef test_b():\n    assert divide(4, 2) == 2\n' > "$REPO/tests/test_b.py"
commit_all "ten tests"
drop9() { python3 - "$1" <<'PY'
import sys
p = sys.argv[1]
text = open(p).read()
gone = "\n\ndef test_d9():\n    assert divide(9, 1) == 9\n"
assert gone in text
open(p, "w").write(text.replace(gone, ""))
PY
}
lock; (cd "$REPO" && mv tests/test_calc.py tests/test_moved.py); drop9 "$REPO/tests/test_moved.py"; gate
failed 1 && has_finding "removed-test tests/test_moved.py" \
  && ok "moved by plain mv with one test dropped: removed-test, on the new path, not deleted-test" || bad "mv dropped" "rc=$RC $OUT"
(cd "$REPO" && git reset -q --hard && git clean -qfd && git mv tests/test_calc.py tests/test_moved.py); drop9 "$REPO/tests/test_moved.py"
lock; gate
failed 1 && has_finding "removed-test tests/test_moved.py" && ok "and the same by git mv" || bad "git mv dropped" "rc=$RC $OUT"
(cd "$REPO" && git reset -q --hard && git clean -qfd && cat tests/test_calc.py tests/test_b.py > tests/test_all.py && rm tests/test_calc.py tests/test_b.py)
lock; gate
[ "$RC" -eq 0 ] && ok "two test files moved into one, every test kept, passes" || bad "merged" "rc=$RC $OUT"
drop9 "$REPO/tests/test_all.py"
lock; gate
failed 1 && has_finding "removed-test tests/test_all.py" \
  && ok "with one test dropped, removed-test: the file is compared with both it came from" || bad "merged dropped" "rc=$RC $OUT"
(cd "$REPO" && git reset -q --hard && git clean -qfd)

echo "integrity: no definitions the list knows"
printf 'test_one() { :; }\ntest_two() { :; }\ndef test_three():\n' > "$REPO/tests/run.test.sh"
printf '{"cases": [1, 2, 3]}\n' > "$REPO/tests/data.json"
commit_all "a shell test"
lock
printf 'test_one() { :; }\n' > "$REPO/tests/run.test.sh"; printf '{}\n' > "$REPO/tests/data.json"
gate
[ "$RC" -eq 0 ] && ! findings | grep -q . && ok "a *.test.sh and a data file that lose lines aren't removed-test" || bad "no defs" "rc=$RC $OUT"
(cd "$REPO" && git reset -q --hard)

echo "integrity: test-runner configuration (one per pattern)"
new_repo "$WORK/config repo"
python3 - "$SCRIPTS" <<'PY' && ok "the list here is the script's test-config list" || bad "config list" "the script's list differs"
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import review_loop as r
assert r.TEST_CONFIG_NAMES == ("pytest.ini", "tox.ini", ".coveragerc", "jest.config.*", "vitest.config.*", ".mocharc*",
                               "karma.conf.*", "playwright.config.*", "cypress.config.*", "phpunit.xml*", ".rspec"), r.TEST_CONFIG_NAMES
PY
configs=()
for f in pytest.ini tox.ini .coveragerc jest.config.js vitest.config.ts .mocharc.yml karma.conf.js \
  playwright.config.ts cypress.config.js phpunit.xml.dist .rspec; do configs+=("$f" "pkg/sub/$f"); done
not_configs=(pyproject.toml setup.cfg package.json Makefile my-pytest.ini tox.ini.bak docs/rspec.md)
lock
for f in "${configs[@]}" "${not_configs[@]}"; do mkdir -p "$REPO/$(dirname "$f")"; echo "a = 1" > "$REPO/$f"; done
gate
failed "${#configs[@]}" && ok "added, they fail the gate, non-zero, no prompt.md" || bad "added configs" "rc=$RC $OUT"
for f in "${configs[@]}"; do has_finding "test-config $f" && ok "test-config $f, added" || bad "added $f" "$(findings)"; done
for f in "${not_configs[@]}"; do ! findings | grep -qF " $f" && ok "not test-runner configuration: $f" || bad "not config $f" "$(findings)"; done
commit_all "configs"
lock
for f in "${configs[@]}"; do echo "b = 2" >> "$REPO/$f"; done
gate
failed "${#configs[@]}" && ok "changed, they fail it" || bad "changed configs" "rc=$RC $OUT"
for f in "${configs[@]}"; do has_finding "test-config $f" && ok "test-config $f, changed" || bad "changed $f" "$(findings)"; done
git -C "$REPO" checkout -q -- .
lock
for f in "${configs[@]}"; do rm "$REPO/$f"; done
gate
failed "${#configs[@]}" && ok "removed, they fail it" || bad "removed configs" "rc=$RC $OUT"
for f in "${configs[@]}"; do has_finding "test-config $f" && ok "test-config $f, removed" || bad "removed $f" "$(findings)"; done
git -C "$REPO" checkout -q -- .

echo "integrity: a root conftest.py"
new_repo "$WORK/conftest repo"
printf 'import pytest\n' > "$REPO/conftest.py"; commit_all conftest
lock
printf '\n\n@pytest.fixture\ndef calc():\n    return 1\n' >> "$REPO/conftest.py"
gate
[ "$RC" -eq 0 ] && ! findings | grep -q . && ok "a root conftest.py that gains a fixture passes" || bad "fixture" "rc=$RC $OUT"
# Each spelling split with a | after its first character, as above.
collection=('c|ollect_ignore = ["tests/test_calc.py"]' 'c|ollect_ignore_glob = ["tests/*_old.py"]' \
  'def p|ytest_collection_modifyitems(config, items):' 'def p|ytest_ignore_collect(collection_path, config):' \
  '    item.a|dd_marker("slow")')
for s in "${collection[@]}"; do
  git -C "$REPO" checkout -q -- conftest.py
  printf '%s\n' "${s/|/}" >> "$REPO/conftest.py"
  lock; gate
  failed 1 && has_finding "skip-marker conftest.py" && ok "one that gains ${s/|/} fails with skip-marker" || bad "conftest ${s/|/}" "rc=$RC $OUT"
done
git -C "$REPO" checkout -q -- conftest.py

echo "integrity: the gate's own files"
new_repo "$WORK/gate config repo"
mkdir -p "$REPO/.agents/review-loop" "$REPO/.agents/skills/x" "$REPO/docs/.agents/review-loop"
printf 'lint: true\n' > "$REPO/.agents/review-loop/checks.txt"; echo notes > "$REPO/.agents/review-loop/README.md"
echo skill > "$REPO/.agents/skills/x/SKILL.md"; echo doc > "$REPO/docs/.agents/review-loop/a.md"
commit_all "the gate's files"
python3 - "$SCRIPTS" <<'PY2' && ok "the gate's own files are those under the script's GATE_DIR" || bad "gate dir" "the script's GATE_DIR differs"
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import review_loop as r
assert r.GATE_DIR == ".agents/review-loop" and r.CHECKS_FILE == ".agents/review-loop/checks.txt", (r.GATE_DIR, r.CHECKS_FILE)
PY2
lock
echo "more: true" >> "$REPO/.agents/review-loop/checks.txt"; echo x > "$REPO/.agents/review-loop/new file.txt"
git -C "$REPO" rm -q .agents/review-loop/README.md
echo more >> "$REPO/.agents/skills/x/SKILL.md"; echo more >> "$REPO/docs/.agents/review-loop/a.md"; echo x > "$REPO/.agents/review-loopy.txt"
gate
failed 3 && has_finding "gate-config .agents/review-loop/checks.txt" && has_finding "gate-config .agents/review-loop/new file.txt" \
  && has_finding "gate-config .agents/review-loop/README.md" \
  && ok "a file under .agents/review-loop/ changed, added or removed: gate-config <path>, non-zero, no prompt.md" || bad "gate-config" "rc=$RC $OUT"
! findings | grep -q 'SKILL.md\|docs/\|loopy' && ok "not the gate's: .agents/skills/, a nested .agents/review-loop/, .agents/review-loopy.txt" || bad "not gate" "$(findings)"
(cd "$REPO" && git reset -q --hard && git clean -qfd && git mv .agents/review-loop/README.md README-gate.md)
lock; gate
failed 1 && has_finding "gate-config .agents/review-loop/README.md" && ok "one moved out of it: gate-config, on the path it left" || bad "moved out" "rc=$RC $OUT"
(cd "$REPO" && git reset -q --hard && git clean -qfd)
printf 'Change the checks.\nreview-loop-allow: .agents/review-loop/**\n' > "$WORK/allow-gate.txt"
lock --text-file "$WORK/allow-gate.txt"
echo "more: true" >> "$REPO/.agents/review-loop/checks.txt"
gate
[ "$RC" -eq 0 ] && has_finding "allowed gate-config .agents/review-loop/checks.txt" && case "$GATED" in "GATE pass round=1 "*" allowed=1 "*) true ;; *) false ;; esac \
  && ok "the allow-list covers gate-config" || bad "allowed gate-config" "rc=$RC $OUT"
git -C "$REPO" checkout -q -- .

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
case "$GATED" in "GATE pass round=1 tree="*" allowed=2 source=agent prompt=$RUN/round-1/prompt.md report="*) true ;; *) false ;; esac \
  && ok "GATE pass counts them, and says where the allow lines came from: allowed=2 source=agent" || bad "GATE allowed=" "$GATED"
python3 - "$RUN/round-1/prompt.md" <<'PY' && ok "prompt.md lists each allowed finding and the allow pathspecs, says they came through the implementer, and asks for an error finding where the requirement doesn't ask for one" || bad "prompt allowed" "$(cat "$RUN/round-1/prompt.md")"
import sys
p = open(sys.argv[1]).read()
at = p.index("## Allowed by review-loop-allow\n\nThe integrity gate let these findings through, on the requirement's `review-loop-allow:` lines:\n\n"
             "- deleted-test `tests/test_calc.py`\n- ci-config `.circleci/config.yml`\n\n"
             "The lock's allow pathspecs: `tests/test_calc.py`, `:(glob).circleci/**`. They came through the implementer: "
             "it wrote the file lock.sh locked, so they aren't from lock.sh's own fetch, and the implementer could have written them itself.\n\n"
             "For each allowed finding, check that the requirement asks for that change. One the requirement doesn't ask for is an **error** finding.")
assert p.index("## Changed files") < at < p.index("Use the requirement and file list above")
PY
report "Meets requirement"; run verdict.sh
case "$LAST" in "REVIEW-LOOP PASS round=1 "*" allowed=2 source=agent") ok "and PASS counts them: allowed=2" ;; *) bad "allowed=" "$LAST" ;; esac
lock --text-file "$WORK/allow.txt"
echo "on: push" > "$REPO/Jenkinsfile"
gate
failed 1 && has_finding "ci-config Jenkinsfile" && has_finding "allowed deleted-test tests/test_calc.py" \
  && ok "a finding no pathspec covers still fails, beside the allowed ones" || bad "uncovered" "rc=$RC $OUT"
git -C "$REPO" checkout -q -- .; rm -rf "$REPO/.circleci" "$REPO/Jenkinsfile"
lock --text-file "$WORK/allow.txt"
gate
[ "$RC" -eq 0 ] && grep -qxF '(none this round)' "$RUN/round-1/prompt.md" && case "$GATED" in *" allowed=0 source=agent "*) true ;; *) false ;; esac \
  && ok "allow lines and no finding they cover: the heading still lists the pathspecs, with none allowed this round" || bad "none allowed" "$(cat "$RUN/round-1/prompt.md")"
printf 'def test_divides():\n    pass\n\n\ndef test_zero():\n    pass\n' > "$REPO/tests/test_calc.py"; commit_all "two tests"
printf 'Retire the zero test, and configure the runner.\nreview-loop-allow: tests/test_calc.py\nreview-loop-allow: pytest.ini\n' > "$WORK/allow2.txt"
retire() { printf 'def test_divides():\n    pass\n' > "$REPO/tests/test_calc.py"; printf '[pytest]\n' > "$REPO/pytest.ini"; }
lock; retire; gate
failed 2 && has_finding "removed-test tests/test_calc.py" && has_finding "test-config pytest.ini" \
  && ok "with no allow line, a removed test and a runner configuration both fail" || bad "unallowed" "rc=$RC $OUT"
lock --text-file "$WORK/allow2.txt"; gate
[ "$RC" -eq 0 ] && has_finding "allowed removed-test tests/test_calc.py" && has_finding "allowed test-config pytest.ini" \
  && case "$GATED" in "GATE pass round=1 "*" allowed=2 source=agent "*) true ;; *) false ;; esac \
  && ok "the allow-list covers removed-test and test-config as it covers the other kinds" || bad "allowed new kinds" "rc=$RC $OUT"

echo "the reviewer's mode and the implementer's harness"
new_repo "$WORK/mode repo"
lock; echo "# change" >> "$REPO/calc.py"
OUT="$(cd "$REPO" && env -u CLAUDECODE -u CODEX_THREAD_ID -u CODEX_SESSION_ID bash "$SCRIPTS/gate.sh" 2>&1)"; RC=$?
[ "$RC" -eq 0 ] && [ "$(gate_json 1 mode)" = subagent ] && [ "$(gate_json 1 harness)" = unknown ] \
  && ok "no --mode → mode subagent in gate.json; no harness in the environment → harness unknown" || bad "default mode" "rc=$RC $(cat "$RUN/round-1/gate.json")"
OUT="$(cd "$REPO" && env -u CODEX_THREAD_ID -u CODEX_SESSION_ID CLAUDECODE=1 bash "$SCRIPTS/gate.sh" 2>&1)"; RC=$?
[ "$RC" -eq 0 ] && [ "$(gate_json 1 harness)" = claude-code ] && ok "CLAUDECODE=1 → harness claude-code" || bad "claude harness" "rc=$RC $OUT"
OUT="$(cd "$REPO" && env -u CLAUDECODE CODEX_THREAD_ID=t bash "$SCRIPTS/gate.sh" 2>&1)"; RC=$?
[ "$RC" -eq 0 ] && [ "$(gate_json 1 harness)" = codex ] && ok "CODEX_THREAD_ID → harness codex" || bad "codex harness" "rc=$RC $OUT"
OUT="$(cd "$REPO" && env -u HERDR_ENV bash "$SCRIPTS/gate.sh" --mode herdr 2>&1)"; RC=$?
LAST="$(printf '%s\n' "$OUT" | tail -n 1)"
[ "$RC" -eq 2 ] && [ "$LAST" = "GATE fail reason=usage" ] && printf '%s\n' "$OUT" | grep -qF "this isn't a Herdr pane" \
  && [ "$(gate_json 1 mode)" = subagent ] && ok "--mode herdr outside a Herdr pane (HERDR_ENV unset) → GATE fail reason=usage, the round as it was" || bad "herdr outside" "rc=$RC $OUT"
OUT="$(cd "$REPO" && HERDR_ENV=1 bash "$SCRIPTS/gate.sh" --mode herdr --reviewer codex 2>&1)"; RC=$?
[ "$RC" -eq 0 ] && [ "$(gate_json 1 mode)" = herdr ] && [ "$(gate_json 1 reviewer)" = codex ] \
  && ok "--mode herdr in a Herdr pane → mode herdr, beside --reviewer" || bad "herdr" "rc=$RC $OUT"
st="$(python3 -c 'import json, sys; s = json.load(open(sys.argv[1])); print(s["gate_mode"], s["gate_harness"])' "$RUN/state.json" 2>&1)"
[ "$st" = "herdr $(gate_json 1 harness)" ] \
  && ok "state.json records the open round's mode and harness too, as gate.json has them" || bad "state mode" "$st"
gate --mode tab
[ "$RC" -eq 2 ] && [ "$LAST" = "GATE fail reason=usage" ] && ok "--mode tab → GATE fail reason=usage" || bad "bad mode" "rc=$RC $OUT"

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

echo "a state.json the scripts can't read"
bad_state_cases gate.sh locked open
same_state_cases gate.sh locked open

finish
