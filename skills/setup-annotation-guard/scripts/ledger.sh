#!/usr/bin/env bash
# Record every comment the cleanup will remove, before anything is removed.
#
#   bash ledger.sh SCRATCHPAD
#
# Run from the repo root. Takes the sha in SCRATCHPAD/base out into
# SCRATCHPAD/base-tree, through a temporary index file kept in the scratchpad
# (`git read-tree`, then `git checkout-index -a`), so every position is the
# base's whatever the setup has edited since, and scans it with the repo's own
# sgconfig.yml, limited to the guard's rules. A path a sparse checkout leaves
# out of the working tree (skip-worktree in the repo's index) is left out of
# the copy too, as the worktree earlier versions used left it out, so the
# ledger holds only what the cleanup, which scans the working tree, can reach. Nothing is written under .git/,
# so it works where .git/ is read-only. Writes:
#
#   SCRATCHPAD/suppressions.txt      each ast-grep-ignore line, path:line:text
#   SCRATCHPAD/removed-comments.jsonl one object per comment the rules match
#
# The tree is no git repository, so git grep runs on it through the repo's
# git directory and the temporary index. It gets a .git/ directory holding
# only a copy of the repo's info/exclude, so the scan skips what .gitignore
# and info/exclude match, as it did in the worktree earlier versions used.
#
# The scan runs on one thread, so its rows come in the same order on every
# run of the same base.
#
# Every ast-grep-ignore in the copy is broken first, so the comments it
# hides are recorded too; its own row reads ast-grep_ignore. Each step runs
# only if the one before it succeeded, and the tree and the index are removed
# either way; ones an interrupted run left behind are removed first, an earlier
# version's worktree directory included (its entry under .git/worktrees/
# stays, for git to prune). Prints `ledger exit N` and exits N; anything but
# 0 is a failure.
set -u

dir="$(cd "$1" && pwd)" || { echo "ledger exit 1"; exit 1; }
repo="$PWD"
tree="$dir/base-tree"
idx="$dir/base-index"
base="$(cat "$dir/base")" || { echo "ledger exit 1"; exit 1; }
gitdir="$(git rev-parse --absolute-git-dir)" || { echo "ledger exit 1"; exit 1; }
exclude="$(git rev-parse --path-format=absolute --git-path info/exclude)" || { echo "ledger exit 1"; exit 1; }

for f in suppressions.txt suppressed removed-comments.jsonl; do
  : > "$dir/$f" || { echo "ledger exit 1"; exit 1; }
done

rm -rf "$tree" "$idx" "$idx.lock" "$dir/skipped" || { echo "ledger exit 1"; exit 1; }
rc=0
(
  export GIT_INDEX_FILE="$idx"
  mkdir "$tree" &&
    git read-tree "$base" &&
    python3 -c '
import subprocess, sys
def entries(*env):
    out = subprocess.run(["env", *env, "git", "ls-files", "-t", "-z"], check=True, capture_output=True).stdout
    return [e for e in out.split(b"\0") if e]
skipped = {e[2:] for e in entries("-u", "GIT_INDEX_FILE") if e.startswith(b"S ")}
sys.stdout.buffer.write(b"".join(e[2:] + b"\0" for e in entries() if e[2:] in skipped))
' > "$dir/skipped" &&
    git update-index -z --skip-worktree --stdin < "$dir/skipped" &&
    git --work-tree="$tree" checkout-index -a &&
    mkdir -p "$tree/.git/info" &&
    { [ ! -e "$exclude" ] || cp "$exclude" "$tree/.git/info/exclude"; } &&
    cd "$tree" &&
    export GIT_DIR="$gitdir" GIT_WORK_TREE="$tree" &&
    { git grep -n -G 'ast-grep[-]ignore' > "$dir/suppressions.txt" || [ $? = 1 ]; } &&
    { git grep -lz -G 'ast-grep[-]ignore' > "$dir/suppressed" || [ $? = 1 ]; } &&
    python3 -c '
import sys
for f in open(sys.argv[1], "rb").read().split(b"\0"):
    if f:
        b = open(f, "rb").read()
        open(f, "wb").write(b.replace(b"ast-grep-ignore", b"ast-grep_ignore"))
' "$dir/suppressed" &&
    ast-grep scan -c "$repo/sgconfig.yml" --no-ignore hidden --globs '!.git' --threads 1 \
      --filter '^no-(comments|docstrings)-' --info --json=stream > "$dir/removed-comments.jsonl"
) || rc=$?
rm -rf "$tree" "$idx" "$idx.lock" "$dir/skipped" || rc=1
echo "ledger exit $rc"
exit "$rc"
