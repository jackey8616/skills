#!/usr/bin/env bash
# Offline tests for scripts/report.sh, the Reply block of SKILL.md: the block
# for each outcome, byte for byte; each refusal, with nothing on stdout; and
# no file written, in a directory of its own.
#
#   bash skills/mine-deviation/tests/report.test.sh
set -uo pipefail

REPORT="$(cd "$(dirname "$0")/.." && pwd)/scripts/report.sh"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

pass=0
fail=0
ok()  { pass=$((pass + 1)); echo "  ok   $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }

# run <args…> — report.sh in $WORK/run, a fresh empty directory, with HOME and
# TMPDIR there too. Stdout in $OUT, stderr in $ERR, exit status in $RC, and the
# files it left anywhere under $WORK/run in $LEFT.
run() {
  rm -rf "$WORK/run" && mkdir -p "$WORK/run/home" "$WORK/run/tmp"
  RC=0
  OUT="$(cd "$WORK/run" && HOME="$WORK/run/home" TMPDIR="$WORK/run/tmp" bash "$REPORT" "$@" 2>"$WORK/err")" || RC=$?
  ERR="$(cat "$WORK/err")"
  LEFT="$(cd "$WORK/run" && find . -mindepth 1 ! -path ./home ! -path ./tmp)"
}

fields() {
  printf '%s\0' --skill ship-check --short "said done without the tests" --outcome "$1" \
    --step "1. Run the project's test command (\`make test\`). It must pass." \
    --what "Told the user the change was done; make test never ran." \
    --why "Nothing stopped me skipping it." \
    --filed "$2" --issue "$3"
}

echo "the block for each outcome"
for row in "filed|none found|https://github.com/o/r/issues/7" \
           "commented|https://github.com/o/r/issues/3|https://github.com/o/r/issues/3#issuecomment-1" \
           "drafted|not checked|/tmp/s/scratchpad/ship-check-deviation.md" \
           "reported|not checked|none: no source"; do
  IFS='|' read -r outcome filed issue <<<"$row"
  mapfile -d '' args < <(fields "$outcome" "$filed" "$issue")
  run "${args[@]}"
  want="## Deviation — ship-check, said done without the tests
Outcome: $outcome

- Step: 1. Run the project's test command (\`make test\`). It must pass.
- What happened: Told the user the change was done; make test never ran.
- Why: Nothing stopped me skipping it.
- Already filed: $filed
- Issue: $issue"
  [ "$RC" -eq 0 ] && [ "$OUT" = "$want" ] && [ -z "$ERR" ] \
    && ok "$outcome: the block, exit 0, nothing on stderr" || bad "$outcome" "rc=$RC out=$OUT err=$ERR"
  [ -z "$LEFT" ] \
    && ok "$outcome: no file written" || bad "$outcome: files" "$LEFT"
done

echo "refusals: exit 2, nothing on stdout, no file"
refused() {  # <what> <stderr text> <args…>
  local what="$1" says="$2"; shift 2
  run "$@"
  [ "$RC" -eq 2 ] && [ -z "$OUT" ] && [ -z "$LEFT" ] && printf '%s' "$ERR" | grep -qF -- "$says" \
    && ok "$what" || bad "$what" "rc=$RC out=$OUT err=$ERR left=$LEFT"
}
for outcome in sent Reported "filed " "" "drafted|reported" none; do
  mapfile -d '' args < <(fields "$outcome" "not checked" "none: no source")
  if [ -z "$outcome" ]; then says="--outcome is missing or empty"; else says="--outcome must be filed, commented, drafted or reported"; fi
  refused "an unknown outcome refused: '$outcome'" "$says" "${args[@]}"
done
mapfile -d '' args < <(fields reported "not checked" "none: no source")
# without <field> — the arguments in $args but that field, in $kept.
without() {
  kept=()
  for ((i = 0; i < ${#args[@]}; i += 2)); do
    [ "${args[i]}" = "--$1" ] || kept+=("${args[i]}" "${args[i + 1]}")
  done
}
for field in skill short outcome step what why filed issue; do
  without "$field"
  refused "--$field missing" "--$field is missing or empty" "${kept[@]}"
done
without why
refused "a field of only spaces" "--why is missing or empty" "${kept[@]}" --why "  "
without step
refused "a field of two lines" "--step must be one line" "${kept[@]}" --step $'a\nb'
refused "a field given twice" "--why given twice" "${args[@]}" --why x
refused "an unknown argument" "unknown argument: --body" "${args[@]}" --body x
refused "a flag with no value" "--issue needs a value" "${args[@]:0:14}" --issue
refused "no arguments" "--skill is missing or empty"

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
