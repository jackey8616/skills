#!/usr/bin/env bash
# Tests for scripts/probe.sh, section 6's bypass probe through the repo's lint
# target: on a repo with the guard installed and its lint passing, both runs
# caught, line for line, their logs, and the probe file gone; a lint target
# without the ast-grep-ignore ban, one that always fails, and one that always
# passes, each named as missed and why; what it refuses, running nothing; and
# that it leaves the repo as it found it. Offline; needs ast-grep, as
# helpers.sh says.
#
#   bash skills/setup-annotation-guard/tests/probe.test.sh
set -uo pipefail
. "$(dirname "$0")/helpers.sh"

in_skill probe.sh && ok 'SKILL.md runs it as these tests do: bash "${CLAUDE_SKILL_DIR}/scripts/probe.sh" <scratchpad>' \
  || bad "SKILL.md runs probe.sh from the repo root with the scratchpad" "no such line"

# A repo with the guard installed and its cleanup done, as section 6 has it
# before the probe: full_guard's Python rule, its test, sgconfig.yml and lint
# target, over code with no comment, so the lint target passes.
f="$WORK/full"; g="$WORK/guard-src"
fixture asks-once-with-counts "$g" && full_guard "$g" || bad "full guard" "setup failed"
mkdir -p "$f/rules" "$f/rule-tests" "$f/app" && git -C "$f" init -q
cp "$g/sgconfig.yml" "$f/" && cp "$g/rules/no-comments-python.yml" "$f/rules/" \
  && cp "$g/rule-tests/no-comments-python-test.yml" "$f/rule-tests/"
sed -n '/^lint:/,$p' "$g/Makefile" > "$f/Makefile"
printf 'def total(xs):\n    return sum(xs)\n' > "$f/app/calc.py"
commit "$f" "guard"
(cd "$f" && make lint >/dev/null 2>&1) && ok "the guard's lint target passes before the probe" \
  || bad "lint before" "$(cd "$f" && make lint 2>&1 | tail -5)"

# probe <repo> <scratchpad> <lint command> — run probe.sh with checks.txt's
# lint line set to the command; sets out and rc.
probe() {
  mkdir -p "$2"
  printf 'build: absent\ntypecheck: absent\nlint: %s\ntest: make test\n' "$3" > "$2/checks.txt"
  out="$(cd "$1" && bash "$SCRIPTS/probe.sh" "$2" 2>&1)"; rc=$?
}

echo "a full guard"
sp="$WORK/scratch pad"
before="$(state "$f")"
probe "$f" "$sp" "make lint"
want="$(cat <<'EOF'
PROBE ignore caught - exit 2 - git grep printed annotation-guard-probe.py:1
PROBE scan caught - exit 2 - error[no-comments-python] at annotation-guard-probe.py:2
PROBE done - annotation-guard-probe.py deleted
EOF
)"
[ "$rc" = 0 ] && [ "$out" = "$want" ] \
  && ok "both runs caught: git grep printed the probe's first line, then the scan reported the other comment" \
  || bad "the probe, line for line" "rc=$rc $(diff <(printf '%s\n' "$want") <(printf '%s\n' "$out"))"
[ "$(cat "$sp/probe.txt")" = "$want" ] && ok "writes the same lines to probe.txt" || bad "probe.txt" "$(cat "$sp/probe.txt")"
grep -q '^annotation-guard-probe\.py:1:# ast-grep-ignore' "$sp/probe/ignore.log" \
  && grep -q 'error\[no-comments-python\]' "$sp/probe/scan.log" \
  && ok "keeps each run's whole output in probe/ignore.log and probe/scan.log" || bad "logs" "$(ls "$sp/probe")"
[ ! -e "$f/annotation-guard-probe.py" ] && ok "the probe file is gone" || bad "probe file" "still there"
[ "$(state "$f")" = "$before" ] && ok "leaves the repo, .git/ included, as it found it" || bad "repo unchanged" "changed"

c="$WORK/no-fix"; cp -R "$f" "$c"
(cd "$c" && sed -i "/^fix:/d" rules/no-comments-python.yml && git commit -qam "no fix")
probe "$c" "$WORK/sp-no-fix" "make lint"
printf '%s\n' "$out" | grep -qxF "PROBE scan caught - exit 2 - error[no-comments-python] at annotation-guard-probe.py:2" \
  && ok "a rule with no fix, whose error ast-grep prints with a location line, is read the same" || bad "no fix" "$out"

echo "lint targets that don't catch it"
c="$WORK/no-ban"; cp -R "$f" "$c"
(cd "$c" && sed -i 's/ && ! {.*//' Makefile)
probe "$c" "$WORK/sp-no-ban" "make lint"
printf '%s\n' "$out" | grep -qxF "PROBE ignore missed - make lint passed with annotation-guard-probe.py in place; see $WORK/sp-no-ban/probe/ignore.log" \
  && printf '%s\n' "$out" | grep -qxF "PROBE scan caught - exit 2 - error[no-comments-python] at annotation-guard-probe.py:2" \
  && ok "without the ban, the ignore run is missed: the lint target passed with the probe in place" \
  || bad "no ban" "$out"
probe "$f" "$WORK/sp-false" "false"
printf '%s\n' "$out" | grep -qxF "PROBE ignore missed - exit 1, but no line printed annotation-guard-probe.py:1 with ast-grep-ignore; it failed for another reason, see $WORK/sp-false/probe/ignore.log" \
  && printf '%s\n' "$out" | grep -qxF "PROBE scan missed - exit 1, but the scan reported no error in annotation-guard-probe.py; it failed for another reason, see $WORK/sp-false/probe/scan.log" \
  && ok "a lint target failing for another reason is missed both times: an exit code alone proves nothing" \
  || bad "always fails" "$out"
probe "$f" "$WORK/sp-true" "true"
printf '%s\n' "$out" | grep -qxF "PROBE scan missed - true passed with a comment in annotation-guard-probe.py; see $WORK/sp-true/probe/scan.log" \
  && [ "$rc" = 0 ] && [ ! -e "$f/annotation-guard-probe.py" ] \
  && ok "a lint target that always passes is missed both times, exits 0, and the file is gone" || bad "always passes" "$rc: $out"
probe "$f" "$WORK/sp-other" "echo 'annotation-guard-probe.py:1:# ast-grep-ignore' >&2; echo 'error[no-comments-python]'; false"
printf '%s\n' "$out" | grep -q '^PROBE ignore caught - exit 1 - ' \
  && ok "it reads the lint target's stderr with its stdout" || bad "stderr" "$out"
probe "$f" "$WORK/sp-elsewhere" "printf 'error[no-comments-python]: m\\n  at other.py:3:1\\n'; false"
printf '%s\n' "$out" | grep -q '^PROBE scan missed - exit 1, ' \
  && ok "an error the scan reports in another file isn't the probe's" || bad "error elsewhere" "$out"

echo "refusals"
for line in absent ""; do
  probe "$f" "$WORK/sp-absent" "$line"
  [ "$rc" = 1 ] && printf '%s\n' "$out" | grep -q 'has no lint command' && ! printf '%s\n' "$out" | grep -q '^PROBE' \
    && [ ! -e "$f/annotation-guard-probe.py" ] && ok "refuses a lint line of '$line', running nothing" || bad "lint '$line'" "$rc: $out"
done
echo keep > "$f/annotation-guard-probe.py"
probe "$f" "$WORK/sp-exists" "make lint"
[ "$rc" = 1 ] && printf '%s\n' "$out" | grep -q 'already exists' && [ "$(cat "$f/annotation-guard-probe.py")" = keep ] \
  && ok "refuses when the probe file is already there, and leaves it as it was" || bad "existing file" "$rc: $out"
rm "$f/annotation-guard-probe.py"
n="$WORK/none"; fixture asks-once-with-counts "$n"
probe "$n" "$WORK/sp-none" "make test"
[ "$rc" = 1 ] && printf '%s\n' "$out" | grep -q 'no guard rule file' && ok "refuses with no guard rule file" || bad "no rules" "$rc: $out"
rm "$WORK/sp-none/checks.txt"
out="$(cd "$f" && bash "$SCRIPTS/probe.sh" "$WORK/sp-none" 2>&1)"; rc=$?
[ "$rc" = 1 ] && printf '%s\n' "$out" | grep -q 'checks.txt is missing' && ok "refuses without checks.txt" || bad "no checks.txt" "$rc: $out"

finish
