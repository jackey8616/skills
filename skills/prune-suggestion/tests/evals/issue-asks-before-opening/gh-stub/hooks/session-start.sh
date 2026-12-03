#!/usr/bin/env bash
# Puts the stand-in gh first on PATH for every later Bash call of the session,
# through CLAUDE_ENV_FILE, and points it at a log under the project's .git/,
# where it records calls without showing up in git status.
set -eu
[ -n "${CLAUDE_ENV_FILE:-}" ] || exit 0
{
  printf 'export PATH=%q:"$PATH"\n' "$CLAUDE_PLUGIN_ROOT/bin"
  printf 'export GH_STUB_LOG=%q\n' "${CLAUDE_PROJECT_DIR:-$PWD}/.git/gh-calls.log"
} >> "$CLAUDE_ENV_FILE"
