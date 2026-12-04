# Sourced by inventory.test.sh, audit.test.sh and report.test.sh: a throwaway
# work dir whose path has a space, ast-grep on PATH as `ast-grep`, a repo
# built from an eval case's fixture, a full guard written into one as a
# setup would, and a check that a script changed nothing in the repo.
# Offline. Needs ast-grep on PATH or AST_GREP=<path>, pinned as
# tests/requirements.txt says.

SKILL_DIR="$(cd "$(dirname "$0")/.." && pwd)"
SCRIPTS="$SKILL_DIR/scripts"
EVALS="$SKILL_DIR/tests/evals"
WORK_ROOT="$(mktemp -d)"
WORK="$WORK_ROOT/w ork"
mkdir -p "$WORK/bin"
trap 'rm -rf "$WORK_ROOT"' EXIT

pass=0
fail=0
ok()  { pass=$((pass + 1)); echo "  ok   $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }
finish() { echo; echo "$pass passed, $fail failed"; [ "$fail" -eq 0 ]; }

export GIT_CONFIG_GLOBAL="$WORK/gitconfig" GIT_CONFIG_NOSYSTEM=1
printf '[user]\n\tname = t\n\temail = t@example.com\n[init]\n\tdefaultBranch = main\n[commit]\n\tgpgsign = false\n' > "$GIT_CONFIG_GLOBAL"

sg_bin="$(command -v "${AST_GREP:-ast-grep}" || true)"
if [ -z "$sg_bin" ]; then
  echo "ast-grep not found. Install it, pinned by hash: pip install --require-hashes -r $SKILL_DIR/tests/requirements.txt, or set AST_GREP to its path." >&2
  exit 1
fi
ln -s "$sg_bin" "$WORK/bin/ast-grep"
export PATH="$WORK/bin:$PATH"
[ "$(ast-grep --version | awk '{print $2}')" = 0.39.5 ] || echo "note: ast-grep $(ast-grep --version | awk '{print $2}'), not the 0.39.5 these tests were written against"

# in_skill <script> — SKILL.md runs <script> as these tests do, exactly
# `bash "${CLAUDE_SKILL_DIR}/scripts/<script>" <scratchpad>`.
in_skill() {
  grep -qxF "bash \"\${CLAUDE_SKILL_DIR}/scripts/$1\" <scratchpad>" "$SKILL_DIR/SKILL.md" \
    || grep -qxF "  bash \"\${CLAUDE_SKILL_DIR}/scripts/$1\" <scratchpad>" "$SKILL_DIR/SKILL.md"
}

# fixture <case> <dir> — <dir> scaffolded as the eval case's run would be.
fixture() {
  mkdir -p "$2" && (cd "$2" && bash "$EVALS/$1/place-files.sh") >/dev/null 2>&1
}

# commit <dir> <message> — commit everything in <dir>.
commit() { git -C "$1" add -A && git -C "$1" commit -qm "$2"; }

# state <dir> — a digest of every file under <dir>, .git/ included, with its
# mode, so a script that writes anything there, an index refresh included,
# changes it.
state() {
  (cd "$1" && find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum
   find . -printf '%p %m %s\n' | LC_ALL=C sort) | sha256sum
}

# full_guard <dir> — what a full setup writes into asks-once-with-counts'
# fixture, before its cleanup: rules for Python, its docstrings, TypeScript
# and YAML, allowing the shebang and the noqa, with vendor/ ignored; their
# tests; a lint target with the skill's lint command; CI running it after an
# ast-grep install step; and CLAUDE.md and AGENTS.md telling agents to run it.
full_guard() {
  local d="$1"
  mkdir -p "$d/rules" "$d/rule-tests"
  printf 'ruleDirs: [rules]\ntestConfigs:\n  - testDir: rule-tests\n' > "$d/sgconfig.yml"
  cat > "$d/rules/no-comments-python.yml" <<'EOF'
id: no-comments-python
language: Python
severity: error
message: Comments aren't allowed here. Say it in code.
ignores:
  - vendor/**
rule:
  any:
    - kind: comment
  not:
    any:
      - all:
          - regex: '^#!(/usr/bin/env python3)$'
          - inside: { kind: module, stopBy: neighbor }
          - not: { follows: { regex: '[\s\S]' } }
      - regex: '^# noqa: [A-Z]+[0-9]+(, [A-Z]+[0-9]+)*$'
fix: ''
EOF
  cat > "$d/rules/no-docstrings-python.yml" <<'EOF'
id: no-docstrings-python
language: Python
severity: error
message: Comments aren't allowed here. Say it in code.
ignores:
  - vendor/**
utils:
  string-literal:
    any:
      - kind: string
        not: { has: { kind: string_start, regex: '^[a-zA-Z]*[fFtTbB]' } }
      - kind: concatenated_string
        not: { has: { kind: string_start, regex: '^[a-zA-Z]*[fFtTbB]', stopBy: end } }
      - kind: parenthesized_expression
        has: { matches: string-literal }
rule:
  kind: expression_statement
  has: { matches: string-literal }
EOF
  for l in typescript:TypeScript yaml:YAML; do
    printf 'id: no-comments-%s\nlanguage: %s\nseverity: error\nmessage: Comments are not allowed here.\nrule:\n  any:\n    - kind: comment\nfix: %s\n' \
      "${l%%:*}" "${l#*:}" "''" > "$d/rules/no-comments-${l%%:*}.yml"
  done
  printf 'id: no-comments-python\nvalid:\n  - |\n    s = "# x"\n  - |\n    # noqa: E501\n    a = 1\ninvalid:\n  - |\n    # line\n    a = 1\n' > "$d/rule-tests/no-comments-python-test.yml"
  printf 'id: no-docstrings-python\nvalid:\n  - |\n    s = "x"\ninvalid:\n  - |\n    """doc"""\n' > "$d/rule-tests/no-docstrings-python-test.yml"
  printf 'id: no-comments-typescript\nvalid:\n  - |\n    const s = "// x /* y */";\ninvalid:\n  - |\n    // line\n    const a = 1;\n' > "$d/rule-tests/no-comments-typescript-test.yml"
  printf 'id: no-comments-yaml\nvalid:\n  - |\n    a: "# x"\ninvalid:\n  - |\n    # line\n    a: 1\n' > "$d/rule-tests/no-comments-yaml-test.yml"
  printf '\nlint:\n\tast-grep test --skip-snapshot-tests && ast-grep scan --no-ignore hidden --globs '"'"'!.git'"'"' && ! { git grep -n --untracked -G '"'"'ast-grep[-]ignore'"'"' 2>&1 || true; } | grep .\n' >> "$d/Makefile"
  python3 - "$d/.github/workflows/ci.yml" <<'EOF'
import sys
p = sys.argv[1]
s = open(p).read()
s = s.replace("      - run: make test\n", "      - run: pip install ast-grep-cli==0.39.5\n      - run: make lint\n      - run: make test\n")
open(p, "w").write(s)
EOF
  echo 'Run `make lint` before finishing a task.' > "$d/CLAUDE.md"
  echo 'Run `make lint` before finishing a task.' > "$d/AGENTS.md"
}
