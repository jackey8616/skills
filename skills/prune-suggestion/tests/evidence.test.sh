#!/usr/bin/env bash
# Offline tests for scripts/evidence.py, in throwaway repos: the name search
# and last commit behind a deletion, the test paths it lists, the redundant
# helpers run through a harness outside the repo, the stacked-logic pieces,
# and that none of it changes a file in the repo or a byte under .git/.
#
#   bash skills/prune-suggestion/tests/evidence.test.sh
set -uo pipefail

SKILL="$(cd "$(dirname "$0")/.." && pwd)"
EVIDENCE="$SKILL/scripts/evidence.py"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/prune-suggestion-evidence.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT
export PYTHONDONTWRITEBYTECODE=1

pass=0
fail=0
ok()  { pass=$((pass + 1)); echo "  ok   $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }

# commit <date> <subject> — commit everything at that date, for both dates.
commit() {
  git add -A
  GIT_AUTHOR_DATE="$1" GIT_COMMITTER_DATE="$1" \
    git -c commit.gpgsign=false -c user.name=fixture -c user.email=fixture@example.com commit -qm "$2"
}

# ev <args> — evidence.py's output, run in the repo; exit status in $rc.
ev() { out="$(cd "$REPO" && python3 "$EVIDENCE" "$@" 2>&1)"; rc=$?; }
has()  { printf '%s\n' "$out" | grep -qxF -- "$1"; }
last() { printf '%s\n' "$out" | tail -n1; }
# expect <label> <line>... — the output holds every line given, whole.
expect() {
  local label="$1" l miss=""; shift
  for l in "$@"; do has "$l" || miss="$miss [$l]"; done
  [ -z "$miss" ] && ok "$label" || bad "$label" "missing$miss in: $out"
}
lacks() { has "$2" && bad "$1" "$out" || ok "$1"; }

REPO="$WORK/repo"
mkdir -p "$REPO" && cd "$REPO" && git init -q -b main .
mkdir -p src tests pkg docs assets
cat > src/calc.py <<'PY'
def orphan(x):
    return x + 1


def shared(x):
    return x * 2


def only_tested(x):
    return x - 1
PY
cat > src/words.py <<'PY'
def parse(s):
    return s.split()


def parse_all(items):
    return [i.strip() for i in items]
PY
cat > src/main.py <<'PY'
from words import parse_all
from slug import slug_a
from flow import route

print(parse_all(["a "]), slug_a("A b"), route(3))
PY
cat > src/other.py <<'PY'
import calc

y = calc.shared(2)
PY
printf 'jobs:\n  run: shared\n' > config.yaml
printf '# Notes\n\nSome text.\n\nCall shared to double.\n' > docs/notes.md
cat > tests/test_calc.py <<'PY'
import unittest
from calc import only_tested


class T(unittest.TestCase):
    def test_only_tested(self):
        self.assertEqual(only_tested(2), 1)

    def test_other(self):
        self.assertTrue(True)
PY
cat > pkg/thing.go <<'GO'
package pkg

func Thing() int { return 1 }

func Kept() int { return 2 }
GO
cat > pkg/thing_test.go <<'GO'
package pkg

import "testing"

func TestThing(t *testing.T) {
	if Thing() != 1 {
		t.Fatal("no")
	}
}
GO
cat > src/legacy.py <<'PY'
def old_way():
    return 0
PY
cat > src/slug.py <<'PY'
def slug_a(s):
    return "-".join(s.lower().split())


def slug_b(text):
    return "-".join(w.lower() for w in text.split())


def slug_c(s):
    return "_".join(s.split())
PY
cat > src/flow.py <<'PY'
def route(n):
    out = []
    if n > 0:
        if n > 1:
            if n > 2:
                out.append("big")
            else:
                out.append("two")
    return out
PY
printf 'build/\n' > .gitignore
commit "2026-01-01T10:00:00+00:00" "Add the fixture"
A="$(git rev-parse HEAD)"
sed -i 's/return x + 1/return x + 2/' src/calc.py
sed -i 's/out.append("two")/out.append("pair")/' src/flow.py
commit "2026-02-01T10:00:00+00:00" "Tweak orphan and route"
B="$(git rev-parse HEAD)"
# A later commit that touches none of the lines under test, so "newest" is
# about the candidate's own lines, not HEAD.
echo "# end" >> docs/notes.md
commit "2026-03-01T10:00:00+00:00" "Touch the notes"
cd - >/dev/null

echo "1. a function nothing references, and its last commit"
ev deletion --name orphan --range src/calc.py:1-2
expect "zero occurrences, the commit is the newest of its lines' (sha, date, subject)" \
  "name orphan at src/calc.py:1" \
  "own src/calc.py:1-2 last-commit $B 2026-02-01T10:00:00+00:00 Tweak orphan and route" \
  "test-path none" "DELETION offered occurrences=0 tests=0"
[ "$rc" -eq 0 ] && ok "exits 0" || bad "exit" "$rc"
ev deletion --name orphan --range src/calc.py:1-1
expect "a range whose only line is older names the older commit" \
  "own src/calc.py:1 last-commit $A 2026-01-01T10:00:00+00:00 Add the fixture"
sed -i 's/return x + 2/return x + 3/' "$REPO/src/calc.py"
ev deletion --name orphan --range src/calc.py:1-2
expect "one uncommitted line: the commit, then uncommitted" \
  "own src/calc.py:1-2 last-commit $A 2026-01-01T10:00:00+00:00 Add the fixture uncommitted"
ev deletion --name orphan --range src/calc.py:2-2
expect "no committed line: uncommitted alone" "own src/calc.py:2 last-commit uncommitted"
git -C "$REPO" checkout -q -- src/calc.py
printf 'def fresh():\n    return 1\n' > "$REPO/src/fresh.py"
ev deletion --name fresh --file src/fresh.py
expect "an untracked file: uncommitted alone" "own-file src/fresh.py last-commit uncommitted" \
  "DELETION offered occurrences=0 tests=0"
rm "$REPO/src/fresh.py"
: > "$REPO/src/empty.py"
ev deletion --file src/empty.py
expect "an empty file: no lines, with no commit to name" "own-file src/empty.py last-commit no lines"
git -C "$REPO" add src/empty.py
ev deletion --file src/empty.py
expect "tracked too" "own-file src/empty.py last-commit no lines"
git -C "$REPO" rm -qf src/empty.py

echo "2. where else a name occurs"
mkdir -p "$REPO/build"
printf 'shared\n' > "$REPO/build/out.txt"
printf 'note\nshared here\n' > "$REPO/scratch.txt"
printf 'x\nx\nshared\n' > "$REPO/local.txt"
echo local.txt >> "$REPO/.git/info/exclude"
ev deletion --name shared --range src/calc.py:5-6
expect "another source file, YAML, Markdown, an untracked file and one only .git/info/exclude hides" \
  "occurrence shared src/other.py:3" "occurrence shared config.yaml:2" \
  "occurrence shared docs/notes.md:5" "occurrence shared scratch.txt:2" \
  "occurrence shared local.txt:3" "DELETION not-offered reason=occurrences occurrences=5 tests=0"
lacks "an occurrence only under a path .gitignore covers isn't counted" "occurrence shared build/out.txt:1"
lacks "nor the candidate's own lines" "occurrence shared src/calc.py:5"
gx="$WORK/global-excludes"; echo scratch.txt > "$gx"
out="$(cd "$REPO" && GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.excludesFile GIT_CONFIG_VALUE_0="$gx" python3 "$EVIDENCE" deletion --name shared --range src/calc.py:5-6 2>&1)"
expect "a global excludes file hides nothing either" "occurrence shared scratch.txt:2"
rm -rf "$REPO/build" "$REPO/scratch.txt" "$REPO/local.txt"

echo "3. whole names only"
ev deletion --name parse --range src/words.py:1-2
expect "parse isn't found in parse_all" "DELETION offered occurrences=0 tests=0"
lacks "no occurrence in main.py" "occurrence parse src/main.py:1"
ev deletion --name parse_all --range src/words.py:5-6
expect "while parse_all is" "occurrence parse_all src/main.py:1" "occurrence parse_all src/main.py:5"

echo "4. a function with its only test"
ev deletion --name only_tested --range src/calc.py:9-10 --range tests/test_calc.py:2-7
expect "a test under tests/, given with it: zero occurrences, the test path partly deleted" \
  "test-path tests/test_calc.py partly-deleted" "DELETION offered occurrences=0 tests=1"
ev deletion --name only_tested --range src/calc.py:9-10
expect "without its test, the test blocks it" "occurrence only_tested tests/test_calc.py:2" \
  "occurrence only_tested tests/test_calc.py:7"
ev deletion --name Thing --range pkg/thing.go:3-3 --range pkg/thing_test.go:1-9
expect "a range over every line of a test file reads deleted, not partly-deleted" \
  "test-path pkg/thing_test.go deleted" "DELETION offered occurrences=0 tests=1"
ev deletion --name Thing --range pkg/thing.go:3-3 --range pkg/thing_test.go:1-4 --range pkg/thing_test.go:5-9
expect "so do two ranges that cover it between them" "test-path pkg/thing_test.go deleted"
ev deletion --name Thing --range pkg/thing.go:3-3 --file pkg/thing_test.go
expect "a *_test.go file, given whole: zero occurrences, the test path deleted" \
  "test-path pkg/thing_test.go deleted" "DELETION offered occurrences=0 tests=1"

echo "5. names, whole files, binary files"
ev deletion --name orphan --name nowhere --range src/calc.py:1-2
expect "a name not in the candidate's own lines is rejected" \
  "name nowhere not in the candidate's own lines" \
  "DELETION not-offered reason=name-not-in-candidate occurrences=0 tests=0"
ev deletion --name old_way --file src/legacy.py
expect "a whole file nothing names is offered" "own-file src/legacy.py last-commit $A 2026-01-01T10:00:00+00:00 Add the fixture" \
  "name old_way at src/legacy.py:1" "DELETION offered occurrences=0 tests=0"
printf 'see\nsrc/legacy.py\n' > "$REPO/docs/paths.md"
ev deletion --name old_way --file src/legacy.py
expect "a file naming its path blocks it, by its path and by the stem inside it" \
  "occurrence src/legacy.py docs/paths.md:2" "occurrence legacy docs/paths.md:2" \
  "DELETION not-offered reason=occurrences occurrences=2 tests=0"
printf 'import legacy\n' > "$REPO/docs/paths.md"
ev deletion --name old_way --file src/legacy.py
expect "a file naming its file name without extension blocks it" "occurrence legacy docs/paths.md:1"
rm "$REPO/docs/paths.md"
printf 'x\000\001\002\nzz old_way\000\n' > "$REPO/assets/data.bin"
ev deletion --name old_way --file src/legacy.py
expect "a name only in a binary file blocks it" "occurrence old_way assets/data.bin:2" \
  "DELETION not-offered reason=occurrences occurrences=1 tests=0"
printf '\377\376old_wayx\000' > "$REPO/assets/data.bin"
ev deletion --name old_way --file src/legacy.py
expect "in a binary file too, only a whole name counts" "DELETION offered occurrences=0 tests=0"
rm "$REPO/assets/data.bin"
ev deletion --name orphan --range src/calc.py:1-99
expect "lines past a file's end are refused" "EVIDENCE error src/calc.py:1-99: lines 1-99 aren't within the file's 10 lines"
[ "$rc" -eq 2 ] && ok "with exit 2" || bad "exit" "$rc"
ev deletion --name orphan --file src/nope.py
expect "a path that isn't a file is refused" "EVIDENCE error src/nope.py is not a file in the working tree"

echo "6. redundant helpers"
printf '["Hello World", "  a  B c ", "x"]\n' > "$WORK/inputs.json"
h() { echo "python3 -c 'import os, sys; sys.path.insert(0, os.path.join(os.environ[\"PRUNE_REPO\"], \"src\")); import slug; print(slug.$1(sys.stdin.read()))'"; }
ev helpers --inputs "$WORK/inputs.json" --helper slug_a src/slug.py:1-2 "$(h slug_a)" --helper slug_b src/slug.py:5-6 "$(h slug_b)"
expect "two that agree: every input with both results, equal, and where each is defined and called" \
  "helper slug_a at src/slug.py:1-2" "helper slug_b at src/slug.py:5-6" \
  "call slug_a src/main.py:2" "call slug_a src/main.py:5" "call slug_b none" \
  'input 1 "Hello World"' '  slug_a "hello-world"' '  slug_b "hello-world"' \
  'input 2 "  a  B c "' '  slug_a "a-b-c"' '  slug_b "a-b-c"' \
  'input 3 "x"' '  slug_a "x"' '  slug_b "x"' \
  "HELPERS helpers=2 inputs=3 equal=3 differ=0 failed=0"
[ "$(printf '%s\n' "$out" | grep -cx '  equal')" = 3 ] && ok "each input marked equal" || bad "equal marks" "$out"
ev helpers --inputs "$WORK/inputs.json" --helper slug_a src/slug.py:1-2 "$(h slug_a)" --helper slug_c src/slug.py:9-10 "$(h slug_c)"
expect "two that don't: the inputs where they differ, both results, not equal" \
  '  slug_a "hello-world"' '  slug_c "Hello_World"' '  slug_c "a_B_c"' \
  "HELPERS helpers=2 inputs=3 equal=1 differ=2 failed=0"
[ "$(printf '%s\n' "$out" | grep -cx '  not-equal')" = 2 ] && ok "two marked not-equal" || bad "not-equal marks" "$out"
ev helpers --inputs "$WORK/inputs.json" --helper slug_a src/slug.py:1-2 "$(h slug_a)" --helper slug_b src/slug.py:5-6 "exit 3"
expect "a harness that fails is reported as failed, its input not compared" \
  '  slug_b failed exit 3 ""' "HELPERS helpers=2 inputs=3 equal=0 differ=0 failed=3"
[ "$(printf '%s\n' "$out" | grep -cx '  not-compared')" = 3 ] && ok "each such input marked not-compared" || bad "not-compared marks" "$out"
# The repro from #79's comment: failures that would read alike as text.
printf '["x"]\n' > "$WORK/one.json"
ev helpers --inputs "$WORK/one.json" --helper slug_a src/slug.py:1-2 'echo oops >&2; exit 3' --helper slug_b src/slug.py:5-6 'echo oops >&2; exit 3'
expect "two harnesses failing alike are not equal" '  slug_a failed exit 3 "oops"' '  slug_b failed exit 3 "oops"' \
  "  not-compared" "HELPERS helpers=2 inputs=1 equal=0 differ=0 failed=1"
ev helpers --inputs "$WORK/one.json" --helper slug_a src/slug.py:1-2 'exit 3' --helper slug_b src/slug.py:5-6 "printf 'error exit 3: '"
expect "nor is a failure equal to a stdout that reads like one" '  slug_a failed exit 3 ""' '  slug_b "error exit 3: "' \
  "  not-compared" "HELPERS helpers=2 inputs=1 equal=0 differ=0 failed=1"
ev helpers --inputs "$WORK/one.json" --helper slug_a src/slug.py:1-2 'sleep 5' --helper slug_b src/slug.py:5-6 'sleep 5' --timeout 0.5
expect "nor two that time out" "  slug_a failed timeout 0.5s" "  slug_b failed timeout 0.5s" \
  "HELPERS helpers=2 inputs=1 equal=0 differ=0 failed=1"
ev helpers --inputs "$WORK/inputs.json" --helper slug_a src/slug.py:1-2 "$(h slug_a)" --helper slug_b src/slug.py:5-6 'touch "$PRUNE_REPO/oops"; echo x'
expect "a harness that writes in the repo is named" "harness-changed-repo oops" \
  "HELPERS helpers=2 inputs=3 equal=1 differ=2 failed=0 harness-changed-repo=1"
rm -f "$REPO/oops"
echo "# changed" >> "$REPO/src/main.py"
ev helpers --inputs "$WORK/inputs.json" --helper slug_a src/slug.py:1-2 "$(h slug_a)" --helper slug_b src/slug.py:5-6 'echo "#" >> "$PRUNE_REPO/src/main.py"; echo x'
expect "so is one that writes to a file already changed" "harness-changed-repo src/main.py"
git -C "$REPO" checkout -q -- src/main.py
ev helpers --inputs "$WORK/inputs.json" --helper slug_a src/slug.py:1-2 "$(h slug_a)" --helper slug_b src/slug.py:5-6 "$(h slug_b)"
lacks "and one that writes nothing isn't" "harness-changed-repo src/main.py"

echo "7. stacked logic"
ev stacked --unit route src/flow.py:1-9 --piece src/flow.py:3-8
expect "the unit, its call sites, the piece and its last commit" \
  "unit route at src/flow.py:1-9" "call route src/main.py:3" "call route src/main.py:5" \
  "piece src/flow.py:3-8 in route last-commit $B 2026-02-01T10:00:00+00:00 Tweak orphan and route" \
  "STACKED units=1 pieces=1 calls=2"
ev stacked --unit route src/flow.py:1-9 --piece src/flow.py:3-6
expect "a piece of older lines names the older commit" \
  "piece src/flow.py:3-6 in route last-commit $A 2026-01-01T10:00:00+00:00 Add the fixture"
ev stacked --unit route src/flow.py:1-4 --piece src/flow.py:3-8
expect "a piece outside every unit is refused" "EVIDENCE error piece src/flow.py:3-8 is inside no --unit"

echo "the date, whatever git's version"
# git's own %cI writes UTC as Z in some versions and +00:00 in others, so the
# script formats the date itself, from the commit's timestamp and offset: a
# check that it never asks git for %cI, then a UTC commit and one at +05:30.
grep -qE -- '--format=[^"]*%cI' "$EVIDENCE" && bad "evidence.py asks git for %cI" "$(grep -nE -- '--format=[^"]*%cI' "$EVIDENCE")" \
  || ok "evidence.py never asks git for %cI, whose UTC form depends on git's version"
TZR="$WORK/tz"; git init -q "$TZR"
(cd "$TZR" && printf 'def u():\n    return 0\n' > u.py && commit "2026-05-01T10:00:00+00:00" "Add u" \
  && printf 'def z():\n    return 0\n' > z.py && commit "2026-05-02T10:00:00+05:30" "Add z")
out="$(cd "$TZR" && python3 "$EVIDENCE" deletion --name u --range u.py:1-2 2>&1)"
expect "a UTC commit's date ends in +00:00" "own u.py:1-2 last-commit $(git -C "$TZR" rev-parse HEAD~1) 2026-05-01T10:00:00+00:00 Add u"
out="$(cd "$TZR" && python3 "$EVIDENCE" deletion --name z --range z.py:1-2 2>&1)"
expect "a commit in another zone keeps its offset" "own z.py:1-2 last-commit $(git -C "$TZR" rev-parse HEAD) 2026-05-02T10:00:00+05:30 Add z"

echo "a SHA-256 repository"
if git init -q --object-format=sha256 "$WORK/sha256" 2>/dev/null; then
  (cd "$WORK/sha256" && printf 'def h():\n    return 1\n' > h.py && commit "2026-04-01T10:00:00+00:00" "Add h")
  S256="$(git -C "$WORK/sha256" rev-parse HEAD)"
  out="$(cd "$WORK/sha256" && python3 "$EVIDENCE" deletion --name h --range h.py:1-2 2>&1)"
  expect "its 64-hex commits are read as commits" "own h.py:1-2 last-commit $S256 2026-04-01T10:00:00+00:00 Add h"
  echo "    return 2" >> "$WORK/sha256/h.py"
  out="$(cd "$WORK/sha256" && python3 "$EVIDENCE" deletion --name h --range h.py:1-3 2>&1)"
  expect "and its uncommitted lines as uncommitted" "own h.py:1-3 last-commit $S256 2026-04-01T10:00:00+00:00 Add h uncommitted"
  out="$(cd "$WORK/sha256" && python3 "$EVIDENCE" stacked --unit h h.py:1-3 --piece h.py:2 2>&1)"
  expect "a piece's last commit too" "piece h.py:2 in h last-commit $S256 2026-04-01T10:00:00+00:00 Add h"
else
  echo "  skip this git can't make a SHA-256 repository"
fi

echo "8. nothing in the repo or .git/ changes"
# Every path in the tree and under .git/, each file's bytes and mode.
snapshot() {
  (cd "$REPO" && find . -print0 | sort -z | while IFS= read -r -d '' p; do
    if [ -f "$p" ] && [ ! -L "$p" ]; then printf '%s %s %s\n' "$(stat -c %a "$p")" "$(sha256sum < "$p" | cut -c1-64)" "$p"
    else printf '%s %s\n' "$(stat -c %F "$p")" "$p"; fi
  done)
}
# A tracked file rewritten with the bytes it had, a second later: the index
# is stat-dirty, and git status or a porcelain git diff would write it back.
cp "$REPO/src/calc.py" "$WORK/same.py"; touch -d '+2 seconds' "$WORK/same.py"; cp -p "$WORK/same.py" "$REPO/src/calc.py"
printf 'untracked shared\n' > "$REPO/untracked.txt"
before="$(snapshot)"
ev deletion --name shared --range src/calc.py:5-6; r1=$rc
ev deletion --name orphan --range src/calc.py:1-2 --file src/legacy.py --name old_way; r2=$rc
ev helpers --inputs "$WORK/inputs.json" --helper slug_a src/slug.py:1-2 "$(h slug_a)" --helper slug_b src/slug.py:5-6 "$(h slug_b)"; r3=$rc
ev stacked --unit route src/flow.py:1-9 --piece src/flow.py:3-8; r4=$rc
ev is-test tests/test_calc.py src/calc.py; r5=$rc
[ "$r1$r2$r3$r4$r5" = 00000 ] && [ "$(snapshot)" = "$before" ] \
  && ok "every kind leaves the tree and every byte under .git/ as they were, the index included" \
  || bad "snapshot" "rc=$r1$r2$r3$r4$r5 $(diff <(echo "$before") <(snapshot))"
(cd "$REPO" && git diff --quiet)
[ "$(snapshot)" != "$before" ] && ok "where a porcelain git diff writes the index: the case is real" \
  || bad "the stat-dirty index" "git diff left .git/index alone"

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
