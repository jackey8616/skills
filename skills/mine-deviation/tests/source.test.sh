#!/usr/bin/env bash
# Offline tests for scripts/source.sh, which finds where to file an issue
# against a skill: a manifest that names it, a checkout with a GitHub origin,
# each way of finding neither, the refusals, and that it writes nothing.
#
#   bash skills/mine-deviation/tests/source.test.sh
set -uo pipefail

SOURCE="$(cd "$(dirname "$0")/.." && pwd)/scripts/source.sh"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
WORK="$(cd "$WORK" && pwd -P)"
# No global, system or environment git config: a url.insteadOf there would
# rewrite the remotes below.
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_COUNT=0

pass=0
fail=0
ok()  { pass=$((pass + 1)); echo "  ok   $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }

# run <dir> — source.sh on <dir>, from $WORK. Output in $OUT, last line in
# $LAST, exit status in $RC.
run() {
  RC=0
  OUT="$(cd "$WORK" && bash "$SOURCE" "$@" 2>&1)" || RC=$?
  LAST="$(printf '%s\n' "$OUT" | tail -n 1)"
}
skill() { mkdir -p "$1" && printf -- '---\nname: x\n---\n' > "$1/SKILL.md"; }
commit() { git -C "$1" -c user.name=a -c user.email=a@a -c commit.gpgsign=false commit -qm "$2"; }
snapshot() { (cd "$WORK" && find . -path ./tmp -prune -o -print | sort | xargs -d '\n' stat -c '%n %s %Y' 2>/dev/null) | md5sum; }

echo "a manifest that names the skill"
skill "$WORK/inst/ship-check"
printf '# example-skills-org/skills @ 0123abc\nother\nship-check\n' > "$WORK/inst/.jackey8616-skills"
run "$WORK/inst/ship-check"
[ "$RC" -eq 0 ] && [ "$LAST" = "SOURCE repo=example-skills-org/skills ref=0123abc via=manifest path=$WORK/inst/.jackey8616-skills" ] \
  && ok "SOURCE repo= via=manifest, exit 0" || bad "manifest" "rc=$RC out=$OUT"
run "inst/ship-check/"
[ "$RC" -eq 0 ] && [ "$LAST" = "SOURCE repo=example-skills-org/skills ref=0123abc via=manifest path=$WORK/inst/.jackey8616-skills" ] \
  && ok "a relative path with a trailing slash" || bad "relative" "rc=$RC out=$OUT"

echo "a checkout with a GitHub origin"
git init -q -b main "$WORK/src" && skill "$WORK/src/skills/ship-check" && git -C "$WORK/src" add -A && commit "$WORK/src" init
sha="$(git -C "$WORK/src" rev-parse --short HEAD)"
for url in https://github.com/example-skills-org/skills.git https://github.com/example-skills-org/skills \
           git@github.com:example-skills-org/skills.git ssh://git@github.com/example-skills-org/skills.git; do
  git -C "$WORK/src" remote remove origin 2>/dev/null; git -C "$WORK/src" remote add origin "$url"
  run "$WORK/src/skills/ship-check"
  [ "$RC" -eq 0 ] && [ "$LAST" = "SOURCE repo=example-skills-org/skills ref=$sha via=checkout remote=$url path=$WORK/src" ] \
    && ok "origin $url" || bad "checkout $url" "rc=$RC out=$OUT"
done
printf '# other-org/other @ 1\nnot-this-one\n' > "$WORK/src/skills/.jackey8616-skills"
run "$WORK/src/skills/ship-check"
[ "$RC" -eq 0 ] && printf '%s' "$LAST" | grep -q '^SOURCE repo=example-skills-org/skills .*via=checkout' \
  && printf '%s' "$OUT" | grep -q "doesn't name ship-check" \
  && ok "a manifest that doesn't name the skill falls through to the checkout" || bad "no-entry" "rc=$RC out=$OUT"
rm "$WORK/src/skills/.jackey8616-skills"

echo "nowhere to file: exit 3, SOURCE none, and why"
skill "$WORK/plain/ship-check"
run "$WORK/plain/ship-check"
[ "$RC" -eq 3 ] && [ "$LAST" = "SOURCE none manifest=absent checkout=no-repo dir=$WORK/plain/ship-check" ] \
  && printf '%s' "$OUT" | grep -q "^source.sh: manifest $WORK/plain/.jackey8616-skills: absent$" \
  && printf '%s' "$OUT" | grep -q "is not in a git repository" \
  && ok "no manifest, not in a repository" || bad "no-repo" "rc=$RC out=$OUT"
git init -q "$WORK/home" && skill "$WORK/home/cwd/installed/ship-check"
run "$WORK/home/cwd/installed/ship-check"
[ "$RC" -eq 3 ] && [ "$LAST" = "SOURCE none manifest=absent checkout=no-remote dir=$WORK/home/cwd/installed/ship-check" ] \
  && ok "no manifest, in a repository with no origin (the eval's home)" || bad "no-remote" "rc=$RC out=$OUT"
git init -q "$WORK/gl" && skill "$WORK/gl/s" && git -C "$WORK/gl" remote add origin https://gitlab.com/o/r.git
run "$WORK/gl/s"
[ "$RC" -eq 3 ] && [ "$LAST" = "SOURCE none manifest=absent checkout=not-github dir=$WORK/gl/s" ] \
  && ok "an origin that isn't GitHub" || bad "not-github" "rc=$RC out=$OUT"
skill "$WORK/bad/ship-check" && printf 'ship-check\n' > "$WORK/bad/.jackey8616-skills"
run "$WORK/bad/ship-check"
[ "$RC" -eq 3 ] && [ "$LAST" = "SOURCE none manifest=unreadable checkout=no-repo dir=$WORK/bad/ship-check" ] \
  && ok "a manifest with no '# owner/repo @ ref' line" || bad "unreadable" "rc=$RC out=$OUT"
skill "$WORK/ne/ship-check" && printf '# o/r @ 1\nother\n' > "$WORK/ne/.jackey8616-skills"
run "$WORK/ne/ship-check"
[ "$RC" -eq 3 ] && [ "$LAST" = "SOURCE none manifest=no-entry checkout=no-repo dir=$WORK/ne/ship-check" ] \
  && ok "a manifest that doesn't name it, and no checkout" || bad "no-entry none" "rc=$RC out=$OUT"

echo "refusals"
run; [ "$RC" -eq 2 ] && [ "$OUT" = "SOURCE refused reason=usage" ] && ok "no argument" || bad "usage" "rc=$RC out=$OUT"
run a b; [ "$RC" -eq 2 ] && [ "$OUT" = "SOURCE refused reason=usage" ] && ok "two arguments" || bad "usage 2" "rc=$RC out=$OUT"
run "$WORK/missing"; [ "$RC" -eq 2 ] && [ "$OUT" = "SOURCE refused reason=not-a-dir" ] && ok "a directory that doesn't exist" || bad "not-a-dir" "rc=$RC out=$OUT"

echo "reads only"
st="$(git -C "$WORK/src" status --porcelain --ignored)"; before="$(snapshot)"
run "$WORK/src/skills/ship-check"; run "$WORK/home/cwd/installed/ship-check"; run "$WORK/inst/ship-check"
after="$(snapshot)"
[ "$after" = "$before" ] && [ "$(git -C "$WORK/src" status --porcelain --ignored)" = "$st" ] \
  && ok "no file written or touched" || bad "writes" "changed"

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
