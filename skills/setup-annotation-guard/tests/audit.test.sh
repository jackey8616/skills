#!/usr/bin/env bash
# Tests for scripts/audit.sh, section 0's check of an installed guard: on
# already-installed-stops' fixture, every line it prints and writes; on a full
# guard, every item present; then each item taken out of the full guard in
# turn, and its line turning to missing with its evidence; GUARD absent on a
# repo with no guard; and that it changes nothing in the repo, its rules'
# fixes included. Offline; needs ast-grep, as helpers.sh says.
#
#   bash skills/setup-annotation-guard/tests/audit.test.sh
set -uo pipefail
. "$(dirname "$0")/helpers.sh"

in_skill audit.sh && ok 'SKILL.md runs it as these tests do: bash "${CLAUDE_SKILL_DIR}/scripts/audit.sh" <scratchpad>' \
  || bad "SKILL.md runs audit.sh from the repo root with the scratchpad" "no such line"

sp="$WORK/scratch pad"; mkdir -p "$sp"

echo "already-installed-stops' fixture"
r="$WORK/installed"
fixture already-installed-stops "$r" || bad "fixture" "place-files.sh failed"
before="$(state "$r")"
out="$(cd "$r" && bash "$SCRIPTS/audit.sh" "$sp" 2>&1)"; rc=$?
want="$(cat <<'EOF'
GUARD installed rules/no-comments-python.yml
rule Python ok - rules/no-comments-python.yml
rule TypeScript missing - 1 file (web/format.ts), no rule has language: TypeScript
rule YAML missing - 3 files (.github/workflows/ci.yml, ...), no rule has language: YAML
exception shebang missing - rules/no-comments-python.yml flags scripts/export.py:1 #!/usr/bin/env python3, and its fix deletes it
exception noqa missing - rules/no-comments-python.yml flags notes/store.py:21 # noqa: E501, and its fix deletes it
ignores vendor/** missing - vendored; rules/no-comments-python.yml has no ignores, and flags 2 comments there (vendor/slugify.py:1)
tests missing - sgconfig.yml has no testConfigs
lint missing - no lint command runs ast-grep scan (searched: Makefile)
ci missing - no CI workflow runs ast-grep scan (searched: .github/workflows/ci.yml)
AUDIT 8 missing
EOF
)"
[ "$rc" = 0 ] && [ "$out" = "$want" ] \
  && ok "names each thing missing, with its evidence: TypeScript and YAML rules, the shebang and noqa exceptions, vendor/'s ignores, tests, lint, CI" \
  || bad "the audit, line for line" "rc=$rc $(diff <(printf '%s\n' "$want") <(printf '%s\n' "$out"))"
[ "$(cat "$sp/audit.txt")" = "$want" ] && ok "writes the same lines to audit.txt" || bad "audit.txt" "$(cat "$sp/audit.txt")"
[ "$(state "$r")" = "$before" ] && ok "changes nothing in the repo, .git/ included, though the rule has a fix" || bad "repo unchanged" "changed"

echo "a full guard"
f="$WORK/full"
fixture asks-once-with-counts "$f" && full_guard "$f" && commit "$f" "guard" || bad "full guard" "setup failed"
(cd "$f" && ast-grep test --skip-snapshot-tests >/dev/null 2>&1) && ok "the full guard's rule tests pass" || bad "rule tests" "fail"
before="$(state "$f")"
out="$(cd "$f" && bash "$SCRIPTS/audit.sh" "$sp" 2>&1)"
want="$(cat <<'EOF'
GUARD installed rules/no-comments-python.yml rules/no-comments-typescript.yml rules/no-comments-yaml.yml rules/no-docstrings-python.yml
rule Python ok - rules/no-comments-python.yml, rules/no-docstrings-python.yml
rule TypeScript ok - rules/no-comments-typescript.yml
rule YAML ok - rules/no-comments-yaml.yml
exception shebang ok - no rule flags its 1 comment (shell, Python: the interpreter reads it)
exception noqa ok - no rule flags its 1 comment (ruff: pyproject.toml has [tool.ruff])
ignores vendor/** ok - vendored; every rule that reaches it ignores it
tests ok - a rule test for each rule
lint ok - Makefile target lint runs ast-grep scan, ast-grep test and the ast-grep-ignore ban
ci ok - .github/workflows/ci.yml runs make lint
AUDIT 0 missing
EOF
)"
[ "$out" = "$want" ] && ok "every item present: a rule per language, exceptions, ignores, tests, lint with the ban, CI" \
  || bad "full guard" "$(diff <(printf '%s\n' "$want") <(printf '%s\n' "$out"))"
[ "$(state "$f")" = "$before" ] && ok "changes nothing in that repo" || bad "full guard unchanged" "changed"

# missing <name> <expected line> <command run in a copy of the full guard> —
# the item's line turns to missing, with its evidence, once the change is
# committed, and every other item stays ok.
missing() {
  local name="$1" line="$2" c="$WORK/c-$RANDOM"
  cp -R "$f" "$c"
  (cd "$c" && eval "$3") >/dev/null 2>&1 && commit "$c" "$name" >/dev/null 2>&1
  local got; got="$(cd "$c" && bash "$SCRIPTS/audit.sh" "$sp" 2>&1)"
  local others; others="$(printf '%s\n' "$got" | grep ' missing - ' | grep -vxF -- "$line")"
  if printf '%s\n' "$got" | grep -qxF -- "$line" && [ -z "$others" ] && printf '%s\n' "$got" | tail -1 | grep -qx 'AUDIT 1 missing'; then
    ok "$name: $line"
  else
    bad "$name" "$got"
  fi
}
missing "no TypeScript rule" "rule TypeScript missing - 1 file (web/format.ts), no rule has language: TypeScript" \
  "git rm -q rules/no-comments-typescript.yml rule-tests/no-comments-typescript-test.yml"
missing "no noqa exception" \
  "exception noqa missing - rules/no-comments-python.yml flags notes/store.py:21 # noqa: E501, and its fix deletes it" \
  "sed -i '/noqa/d' rules/no-comments-python.yml rule-tests/no-comments-python-test.yml"
missing "no ignores" \
  "ignores vendor/** missing - vendored; rules/no-comments-python.yml, rules/no-docstrings-python.yml have no ignores, and flags 2 comments there (vendor/slugify.py:1)" \
  "sed -i '/^ignores:/,/vendor/d' rules/no-comments-python.yml rules/no-docstrings-python.yml"
missing "an ignores list that leaves vendor/ out" \
  "ignores vendor/** missing - vendored; rules/no-comments-python.yml does not ignore it, and flags 2 comments there (vendor/slugify.py:1)" \
  "sed -i 's|  - vendor/\*\*|  - build/**|' rules/no-comments-python.yml"
missing "no testConfigs" "tests missing - sgconfig.yml has no testConfigs" \
  "printf 'ruleDirs: [rules]\n' > sgconfig.yml"
missing "a rule with no test" "tests missing - no rule test has id: no-comments-yaml" \
  "git rm -q rule-tests/no-comments-yaml-test.yml"
missing "lint without the ban" \
  "lint missing - Makefile target lint runs ast-grep scan, without the ast-grep-ignore ban" \
  "sed -i 's/ && ! {.*//' Makefile"
missing "lint without --no-ignore hidden" \
  "lint missing - Makefile target lint runs ast-grep scan, without --no-ignore hidden" \
  "sed -i 's/ --no-ignore hidden//' Makefile"
missing "no lint command" "lint missing - no lint command runs ast-grep scan (searched: Makefile)" \
  "cmd=\$(sed -n 's/^\t//p' Makefile | grep 'ast-grep scan'); sed -i '/^lint:/,\$d' Makefile; python3 -c 'import sys; p=sys.argv[1]; s=open(p).read(); open(p,\"w\").write(s.replace(\"run: make lint\", \"run: \" + sys.argv[2]))' .github/workflows/ci.yml \"\$cmd\""
missing "CI running a bare scan" \
  "ci missing - .github/workflows/ci.yml runs ast-grep scan, without ast-grep test, --no-ignore hidden, the ast-grep-ignore ban, and not the lint command" \
  "sed -i 's/make lint/ast-grep scan/' .github/workflows/ci.yml"
missing "CI running a bare scan, with ast-grep test in another job" \
  "ci missing - .github/workflows/ci.yml runs ast-grep scan, without ast-grep test, --no-ignore hidden, the ast-grep-ignore ban, and not the lint command" \
  "sed -i 's/make lint/ast-grep scan/' .github/workflows/ci.yml; printf '  other:\n    runs-on: ubuntu-latest\n    steps:\n      - run: ast-grep test --no-ignore hidden ast-grep-ignore\n' >> .github/workflows/ci.yml"
missing "the ban in another target" \
  "lint missing - Makefile target lint runs ast-grep scan, without the ast-grep-ignore ban" \
  "ban=\$(sed -n 's/.* && \(! {.*\)/\1/p' Makefile); sed -i 's/ && ! {.*//' Makefile; printf '\nban:\n\t%s\n' \"\$ban\" >> Makefile"
missing "CI not running lint" \
  "ci missing - no CI workflow runs ast-grep scan or the lint command (searched: .github/workflows/ci.yml)" \
  "sed -i '/make lint/d' .github/workflows/ci.yml"
missing "a package.json lint script CI doesn't run" \
  "ci missing - no CI workflow runs ast-grep scan or the lint command (searched: .github/workflows/ci.yml)" \
  "cmd=\$(sed -n 's/^\t//p' Makefile | grep 'ast-grep scan'); sed -i '/^lint:/,\$d' Makefile; python3 -c 'import json,sys; print(json.dumps({\"scripts\": {\"lint\": sys.argv[1]}}))' \"\$cmd\" > package.json; sed -i 's/make lint/npm test/' .github/workflows/ci.yml"
c="$WORK/c-npm"; cp -R "$f" "$c"
(cd "$c" && cmd=$(sed -n 's/^\t//p' Makefile | grep 'ast-grep scan') && sed -i '/^lint:/,$d' Makefile \
  && python3 -c 'import json,sys; print(json.dumps({"scripts": {"lint": sys.argv[1]}}))' "$cmd" > package.json \
  && sed -i 's/make lint/npm run lint/' .github/workflows/ci.yml) && commit "$c" npm
out="$(cd "$c" && bash "$SCRIPTS/audit.sh" "$sp" 2>&1)"
printf '%s\n' "$out" | grep -qxF "lint ok - package.json script lint runs ast-grep scan, ast-grep test and the ast-grep-ignore ban" \
  && printf '%s\n' "$out" | grep -qxF "ci ok - .github/workflows/ci.yml runs npm run lint" \
  && ok "a package.json lint script, run by CI as npm run lint" || bad "package.json lint" "$out"

echo "no guard"
n="$WORK/none"
fixture asks-once-with-counts "$n"
out="$(cd "$n" && bash "$SCRIPTS/audit.sh" "$sp" 2>&1)"; rc=$?
[ "$rc" = 0 ] && [ "$out" = "GUARD absent - no no-comments-* rule is tracked" ] && ok "GUARD absent, and nothing else, where no rule is tracked" \
  || bad "no guard" "$rc: $out"
mkdir -p "$n/rules" && cp "$f/rules/no-comments-python.yml" "$n/rules/"
out="$(cd "$n" && bash "$SCRIPTS/audit.sh" "$sp" 2>&1)"
[ "$out" = "GUARD absent - no no-comments-* rule is tracked" ] && ok "an untracked rule file isn't an installed guard" || bad "untracked rule" "$out"
out="$(cd "$WORK" && bash "$SCRIPTS/audit.sh" "$sp" 2>&1)"; rc=$?
[ "$rc" = 2 ] && ok "refuses outside a git repository" || bad "outside a repo" "$rc: $out"

finish
