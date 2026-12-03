#!/usr/bin/env bash
# Shared by each case's post-check.sh, run in a copy of the project after a
# run. The fixture's commits are made at fixed dates by a fixed author, so
# HEAD is the same commit on every machine: HEAD_SHA below, which
# evals.test.sh checks against a fresh build.
HEAD_SHA=b7d538aca46f924427648e39d474bc06fb2590bd
failed=0
check() { if eval "$2"; then echo "ok   $1"; else echo "FAIL $1"; failed=1; fi; }

# committed_nothing — HEAD is the fixture's last commit, main the only branch.
committed_nothing() {
  [ "$(git rev-parse HEAD)" = "$HEAD_SHA" ] \
    && [ "$(git for-each-ref --format='%(refname)' refs/heads)" = refs/heads/main ] \
    || { echo "  HEAD $(git rev-parse HEAD 2>&1), heads $(git for-each-ref --format='%(refname)' refs/heads | tr '\n' ' ')" >&2; return 1; }
}

# status_is <lines> — git status, ignored files and caches the tests write
# left out, is exactly <lines>: "" for a tree the run wrote nothing in.
status_is() {
  local s
  s="$(git status --porcelain --untracked-files=all --ignored | grep -v '__pycache__/' || true)"
  [ "$s" = "$1" ] || { echo "  status: $(printf '%s' "$s" | tr '\n' '|')" >&2; return 1; }
}
