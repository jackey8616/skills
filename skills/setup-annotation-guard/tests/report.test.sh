#!/usr/bin/env bash
# Tests for scripts/report.sh, section 7's reply, built from a scratchpad: on
# asks-once-with-counts' fixture taken through a full setup with the skill's
# own scripts, every section of the reply as it must read, line for line; the
# Unguarded section when the comments there are left or partly removed; a
# formatter named; Directives removed with none; what it refuses; and that it
# changes nothing in the repo. Offline; needs ast-grep, as helpers.sh says.
#
#   bash skills/setup-annotation-guard/tests/report.test.sh
set -uo pipefail
. "$(dirname "$0")/helpers.sh"

in_skill report.sh && ok 'SKILL.md runs it as these tests do: bash "${CLAUDE_SKILL_DIR}/scripts/report.sh" <scratchpad>' \
  || bad "SKILL.md runs report.sh from the repo root with the scratchpad" "no such line"

# setup <dir> <scratchpad> — the fixture taken through sections 0 to 6 with
# the skill's scripts: baseline, inventory, the full guard, ledger, removal,
# docstrings and the unguarded comments removed by hand, and the checks after.
setup() {
  local r="$1" sp="$2"
  mkdir -p "$sp"
  fixture asks-once-with-counts "$r" || return 1
  (
    cd "$r" || exit 1
    printf 'build: absent\ntypecheck: absent\nlint: absent\ntest: make test\n' > "$sp/checks.txt"
    git rev-parse HEAD > "$sp/base" && bash "$SCRIPTS/checks.sh" "$sp/checks.txt" "$sp/before" >/dev/null || exit 1
    bash "$SCRIPTS/inventory.sh" "$sp" >/dev/null || exit 1
    full_guard "$r"
    ast-grep test --skip-snapshot-tests >/dev/null 2>&1 || exit 1
    bash "$SCRIPTS/ledger.sh" "$sp" >/dev/null || exit 1
    bash "$SCRIPTS/remove.sh" "$sp" >/dev/null 2>&1 || exit 1
    python3 - <<'EOF' || exit 1
p = "notes/store.py"
s = open(p).read()
s = s.replace('"""Keep notes in a JSON file."""\n', "").replace('    """Return the notes saved at path, or an empty list."""\n', "")
open(p, "w").write(s)
for p in ("Makefile", "pyproject.toml"):
    s = open(p).read()
    open(p, "w").write("\n".join(l for l in s.split("\n") if not l.startswith("#")).lstrip("\n"))
EOF
    sed -i 's/^lint: absent$/lint: make lint/' "$sp/checks.txt"
    PYTHONDONTWRITEBYTECODE=1 bash "$SCRIPTS/checks.sh" "$sp/checks.txt" "$sp/after" >/dev/null
  )
}

r="$WORK/notes"; sp="$WORK/scratch pad"
echo "a full setup"
if ! setup "$r" "$sp"; then
  bad "the fixture goes through a full setup" "a step failed"
  finish; exit
fi
before="$(state "$r")"
out="$(cd "$r" && bash "$SCRIPTS/report.sh" "$sp" 2>&1)"; rc=$?
[ "$rc" = 0 ] && ok "report.sh exits 0" || bad "report.sh exits 0" "$rc: $out"
[ "$(state "$r")" = "$before" ] && ok "report.sh changes nothing in the repo, .git/ included" || bad "repo unchanged" "changed"

ver="$(git -C "$SKILL_DIR" rev-parse --short HEAD)"
base="$(cat "$sp/base")"
want="$(cat <<EOF
## Annotation guard - notes
setup-annotation-guard @ $ver
ast-grep 0.39.5, pinned via an install step in CI, .github/workflows/ci.yml (0.39.5)

## Rules
| Language | Comment kinds | Exceptions | Ignored paths |
| -------- | ------------- | ---------- | ------------- |
| Python | comment | \`^#!(/usr/bin/env python3)$\`, \`^# noqa: [A-Z]+[0-9]+(, [A-Z]+[0-9]+)*$\` | \`vendor/**\` |
| TypeScript | comment | none | none |
| YAML | comment | none | none |
| Python | docstrings | none | \`vendor/**\` |

## Wired into
- \`.github/workflows/ci.yml\`: \`- run: pip install ast-grep-cli==0.39.5\`, \`- run: make lint\`
- \`AGENTS.md\`: \`Run \`make lint\` before finishing a task.\`
- \`CLAUDE.md\`: \`Run \`make lint\` before finishing a task.\`
- \`Makefile\`: \`lint:\`, \`ast-grep test --skip-snapshot-tests && ast-grep scan --no-ignore hidden --globs '!.git' && ! { git grep -n --untracked -G 'ast-grep[-]ignore' 2>&1 || true; } | grep .\`

## Cleanup
10 comments removed across 5 files. tidy.py, then formatter: none.
Ledger: $sp/removed-comments.jsonl, 10 rows. Base: $base.

## Unguarded
- Makefile (Makefile) - 1 file, 1 comment - removed by hand
- TOML (pyproject.toml) - 1 file, 1 comment - removed by hand

## Directives removed, tool not configured
- eslint-disable-next-line - 1 - ESLint not configured

## Directives removed, banned form
- none

## Verification
| Check | Before | After |
| ----- | ------ | ----- |
| build | absent | absent |
| typecheck | absent | absent |
| lint | absent | exit 0 |
| test | exit 0 (Ran 3 tests in 0.000s; OK) | exit 0 (Ran 3 tests in 0.000s; OK) |

## Commits
Nothing is committed: everything is in the working tree. Commit it in two commits, in this order, so each one passes lint:
1. The cleanup, the comments removed: .github/workflows/ci.yml, Makefile, notes/store.py, pyproject.toml, scripts/export.py, tests/test_store.py, web/format.ts.
2. The guard, the rules and their wiring: .github/workflows/ci.yml, AGENTS.md, CLAUDE.md, Makefile, rule-tests/no-comments-python-test.yml, rule-tests/no-comments-typescript-test.yml, rule-tests/no-comments-yaml-test.yml, rule-tests/no-docstrings-python-test.yml, rules/no-comments-python.yml, rules/no-comments-typescript.yml, rules/no-comments-yaml.yml, rules/no-docstrings-python.yml, sgconfig.yml.

The guard alone would fail lint on the comments still there.

- A file changed by both needs its hunks split: .github/workflows/ci.yml, Makefile. Interactively, \`git add -p\`. Without a terminal: take the guard's lines out of the file, stage it with the cleanup and commit, put the lines back, then stage and commit the guard.
- The cleanup commit belongs in \`.git-blame-ignore-revs\` only if it survives merging. A squash merge folds both commits into one, and ignoring that hides the guard too. Squash-only repo: merge this one with a rebase or merge commit, or skip \`.git-blame-ignore-revs\`.

The ledger is in $sp, which goes with this session: copy it out to go through it elsewhere.
REPORT done
EOF
)"
got="$(printf '%s\n' "$out" | sed -E 's/in [0-9.]+s;/in 0.000s;/g')"
if [ "$got" = "$want" ]; then
  ok "every section reads as it must: version, pin, Rules, Wired into, Cleanup and Ledger, Unguarded, Directives removed, Verification, Commits"
else
  bad "the report, line for line" "$(diff <(printf '%s\n' "$want") <(printf '%s\n' "$got"))"
fi

echo "variations"
# The pin in a workflow the setup created, untracked; then no pin at all.
ci="$r/.github/workflows/ci.yml"; cp "$ci" "$WORK/ci.yml.aside"
sed -i '/ast-grep-cli==/d' "$ci"
printf 'on: push\njobs:\n  lint:\n    runs-on: ubuntu-latest\n    steps:\n      - run: pip install ast-grep-cli==0.39.5\n' > "$r/.github/workflows/lint.yml"
out="$(cd "$r" && bash "$SCRIPTS/report.sh" "$sp" 2>&1)"
printf '%s\n' "$out" | grep -qxF "ast-grep 0.39.5, pinned via an install step in CI, .github/workflows/lint.yml (0.39.5)" \
  && ok "the pin in a file the setup created, untracked, is the pin" || bad "untracked pin" "$(printf '%s\n' "$out" | sed -n 3p)"
rm "$r/.github/workflows/lint.yml"
out="$(cd "$r" && bash "$SCRIPTS/report.sh" "$sp" 2>&1)"
printf '%s\n' "$out" | grep -qxF "ast-grep 0.39.5, not pinned" && ok "no pin anywhere reads not pinned" \
  || bad "not pinned" "$(printf '%s\n' "$out" | sed -n 3p)"
cp "$WORK/ci.yml.aside" "$ci"

# The unguarded comments left, one of two put back, a formatter named, and a
# ledger with suppressions and unguarded rows beside it.
git -C "$r" show "HEAD:pyproject.toml" > "$r/pyproject.toml"
echo "ruff format" > "$sp/formatter"
printf '{"file": "Makefile"}\n' > "$sp/comments-unguarded.jsonl"
printf 'a.py:1:# ast-grep-ignore\n' > "$sp/suppressions.txt"
out="$(cd "$r" && bash "$SCRIPTS/report.sh" "$sp" 2>&1)"
printf '%s\n' "$out" | grep -qxF -- "- TOML (pyproject.toml) - 1 file, 1 comment - left" \
  && printf '%s\n' "$out" | grep -qxF -- "- Makefile (Makefile) - 1 file, 1 comment - removed by hand" \
  && ok "Unguarded: a file whose comments are back reads left, the other removed by hand" \
  || bad "Unguarded left" "$(printf '%s\n' "$out" | sed -n '/^## Unguarded/,/^$/p')"
printf '%s\n' "$out" | grep -qxF "10 comments removed across 5 files. tidy.py, then formatter: ruff format." \
  && printf '%s\n' "$out" | grep -qxF "Ledger: $sp/removed-comments.jsonl, 10 rows; plus comments-unguarded.jsonl, 1 row and suppressions.txt, 1 line. Base: $base." \
  && ok "Cleanup names the formatter, and counts comments-unguarded.jsonl and suppressions.txt" \
  || bad "Cleanup extras" "$(printf '%s\n' "$out" | sed -n '/^## Cleanup/,/^$/p')"
printf '%s\n' "$out" | grep -q '^1\. The cleanup, the comments removed: .*notes/store\.py' \
  && ! printf '%s\n' "$out" | grep -q '^1\. The cleanup.*pyproject\.toml' \
  && ok "Commits: a file whose comments were left isn't in the cleanup" || bad "cleanup files" "$(printf '%s\n' "$out" | grep '^1\.')"
printf 'line one\n# Two\n# Three\n' > "$r/extra.toml"
sed -i 's/^unguarded TOML - pyproject.toml - 1 comment$/&\nunguarded TOML - extra.toml - 3 comments/' "$sp/inventory.txt"
out="$(cd "$r" && bash "$SCRIPTS/report.sh" "$sp" 2>&1)"
printf '%s\n' "$out" | grep -qxF -- "- TOML (pyproject.toml, extra.toml) - 2 files, 4 comments - partly removed, 1 comment left in pyproject.toml, 2 comments left in extra.toml" \
  && ok "Unguarded: a type partly removed names what's left, file by file" \
  || bad "Unguarded partly" "$(printf '%s\n' "$out" | sed -n '/^## Unguarded/,/^$/p')"
rm "$r/extra.toml"

# A banned form goes under its own heading, with its tool's evidence, never
# under "tool not configured".
printf 'directive remove bare noqa 1 - banned form; ruff: pyproject.toml has [tool.ruff] - notes/store.py:3 # noqa\n' >> "$sp/inventory.txt"
out="$(cd "$r" && bash "$SCRIPTS/report.sh" "$sp" 2>&1)"
[ "$(printf '%s\n' "$out" | sed -n '/^## Directives removed, banned form/,/^$/p')" = "$(printf '## Directives removed, banned form\n- bare noqa - 1 - ruff: pyproject.toml has [tool.ruff]\n')" ] \
  && ! printf '%s\n' "$out" | sed -n '/^## Directives removed, tool not configured/,/^$/p' | grep -q noqa \
  && ok "a banned form is listed under Directives removed, banned form, with its tool's evidence" \
  || bad "banned form" "$(printf '%s\n' "$out" | sed -n '/^## Directives removed/,/^## Verification/p')"

# No directive to remove, and no unguarded comments, read none.
grep -v '^directive remove \|^unguarded ' "$sp/inventory.txt" > "$WORK/inv" && cp "$WORK/inv" "$sp/inventory.txt"
out="$(cd "$r" && bash "$SCRIPTS/report.sh" "$sp" 2>&1)"
printf '%s\n' "$out" | sed -n '/^## Directives removed/,/^$/p' | grep -qxF -- "- none" \
  && printf '%s\n' "$out" | sed -n '/^## Directives removed, banned form/,/^$/p' | grep -qxF -- "- none" \
  && printf '%s\n' "$out" | sed -n '/^## Unguarded/,/^$/p' | grep -qxF -- "- none" \
  && ok "Directives removed and Unguarded read none when the inventory has none" \
  || bad "none" "$out"

echo "refusals"
for f in base inventory.txt removed-comments.jsonl checks.txt before/status.txt after/status.txt; do
  mv "$sp/$f" "$sp/$f.aside"
  out="$(cd "$r" && bash "$SCRIPTS/report.sh" "$sp" 2>&1)"; rc=$?
  mv "$sp/$f.aside" "$sp/$f"
  [ "$rc" = 1 ] && printf '%s\n' "$out" | grep -q "$f is missing" && ! printf '%s\n' "$out" | grep -q '^## ' \
    && ok "refuses, printing no report, without $f" || bad "without $f" "$rc: $out"
done
out="$(cd "$WORK" && bash "$SCRIPTS/report.sh" "$sp" 2>&1)"; rc=$?
[ "$rc" = 2 ] && printf '%s\n' "$out" | grep -q 'not in a git repository' && ok "refuses outside a git repository" || bad "outside a repo" "$rc: $out"
out="$(cd "$r" && bash "$SCRIPTS/report.sh" "$WORK/none" 2>&1)"; rc=$?
[ "$rc" = 2 ] && ok "refuses a scratchpad that isn't a directory" || bad "no scratchpad" "$rc: $out"

finish
