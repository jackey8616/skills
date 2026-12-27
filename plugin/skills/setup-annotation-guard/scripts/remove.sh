#!/usr/bin/env bash
# Remove the comments the guard's rules ban, then tidy what that leaves.
#
#   bash remove.sh SCRATCHPAD
#
# Run from the repo root, once every ast-grep-ignore is deleted. Snapshots
# the working tree into the directory SCRATCHPAD/snap: a copy of each
# tracked file's working-tree bytes under its repo path, so the setup's own
# edits aren't taken for removals. A tracked file the tree doesn't have
# (deleted, or left out by a sparse checkout) is left out, a submodule is
# skipped, and a symlink is copied as a link. Whatever was at SCRATCHPAD/snap
# is replaced. Nothing is written under .git/, so it works where .git/ is
# read-only.
#
# Each removal is a pair: a --json=stream scan records exactly what the same
# scan with -U then deletes. One rule per pair, every no-comments-* and
# no-docstrings-* rule in rules/ in name order: when several rules fix one
# file (an HTML file's comment, <script>, and <style>), one -U keeps only
# one rule's fixes. Then the empty {} that {/* … */} leaves in JSX, in the
# files the removal changed. Then tidy.py on all the records, in order.
#
# Nothing is removed if a guard rule matches inside a submodule: its
# comments aren't the repo's, and the ledger, taken from a checkout without
# submodules, has none of them. Each rule's ignores must list the path.
#
# Exits with tidy.py's status (3: lines to fix by hand), or 2 if a step
# fails. ast-grep exiting 1 is expected, since it reports every match as an
# error, and matches without a fix (docstrings) remain after -U; its messages
# are shown only when it fails.
set -u
shopt -s nullglob

dir="$(cd "$1" && pwd)" || exit 2
here="$(cd "$(dirname "$0")" && pwd)"

scan() {
  local err rc
  { err="$(ast-grep scan "$@" 2>&1 1>&3 3>&-)"; rc=$?; } 3>&1
  [ "$rc" -le 1 ] || { printf '%s\n' "$err" >&2; echo "ast-grep scan $* exited $rc" >&2; exit 2; }
}

snap="$dir/snap"
rm -rf "$snap" || exit 2
python3 - "$snap" <<'EOF' || { echo "snapshot: can't copy the working tree to $snap" >&2; exit 2; }
import os, shutil, stat, subprocess, sys
snap = sys.argv[1]
os.mkdir(snap)
seen, n = set(), 0
for entry in subprocess.run(["git", "ls-files", "-s", "-z"], check=True, capture_output=True).stdout.split(b"\0"):
    if not entry:
        continue
    meta, path = entry.split(b"\t", 1)
    if meta.startswith(b"160000 ") or path in seen:
        continue
    seen.add(path)
    src, dst = os.fsdecode(path), os.path.join(snap, os.fsdecode(path))
    try:
        mode = os.lstat(src).st_mode
    except (FileNotFoundError, NotADirectoryError):
        continue
    if not (stat.S_ISLNK(mode) or stat.S_ISREG(mode)):
        continue
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if stat.S_ISLNK(mode):
        os.symlink(os.readlink(src), dst)
    else:
        shutil.copyfile(src, dst)
    n += 1
print(f"snapshot {snap} ({n} files)")
EOF

cuts="$dir/cuts"
rm -rf "$cuts" && mkdir "$cuts" || exit 2

subs=()
while IFS= read -r -d '' e; do
  case "$e" in 160000\ *) subs+=("${e#*$'\t'}") ;; esac
done < <(git ls-files -s -z)
if [ "${#subs[@]}" -gt 0 ]; then
  scan --no-ignore hidden --globs '!.git' --filter '^no-(comments|docstrings)-' --json=stream > "$cuts/all.jsonl"
  python3 - "$cuts/all.jsonl" "${subs[@]}" <<'EOF' || exit 2
import json, sys
path, *subs = sys.argv[1:]
files = {json.loads(line)["file"] for line in open(path, encoding="utf-8") if line.strip()}
hit = [s for s in subs if any(f.startswith(s + "/") for f in files)]
for s in hit:
    print(f"submodule {s}: the guard's rules match in it; add {s}/** to every rule's ignores", file=sys.stderr)
sys.exit(1 if hit else 0)
EOF
  rm "$cuts/all.jsonl"
fi

n=0
for rule in rules/*.yml; do
  id="$(basename "$rule" .yml)"
  case "$id" in no-comments-*|no-docstrings-*) ;; *) continue ;; esac
  re="$(printf '%s' "$id" | sed 's/[][\\.*+?(){}|^$]/\\&/g')"
  n=$((n + 1)); out="$cuts/$(printf %02d "$n").jsonl"
  : > "$out" || exit 2
  scan --no-ignore hidden --globs '!.git' --filter "^$re\$" --json=stream > "$out"
  scan --no-ignore hidden --globs '!.git' --filter "^$re\$" -U > /dev/null
done

files=()
while IFS= read -r -d '' f; do files+=("$f"); done < <(python3 - "$snap" <<'EOF'
import os, sys
snap = sys.argv[1]
paths = sorted(os.fsencode(os.path.relpath(os.path.join(top, name), snap))
               for top, _, names in os.walk(snap) for name in names)
for path in paths:
    dst = os.path.join(snap, os.fsdecode(path))
    src = os.fsdecode(path)
    if os.path.islink(dst) or os.path.islink(src) or not os.path.isfile(src):
        continue
    with open(dst, "rb") as a, open(src, "rb") as b:
        if a.read() != b.read():
            sys.stdout.buffer.write(path + b"\0")
EOF
)
for lang in Tsx JavaScript; do
  n=$((n + 1)); out="$cuts/$(printf %02d "$n").jsonl"
  : > "$out" || exit 2
  [ "${#files[@]}" -gt 0 ] || continue
  jsx="{id: empty-jsx, language: $lang, rule: {kind: jsx_expression, regex: '^\{\s*\}\$'}, fix: ''}"
  scan --inline-rules "$jsx" --json=stream "${files[@]}" > "$out"
  scan --inline-rules "$jsx" -U "${files[@]}" > /dev/null
done

python3 "$here/tidy.py" --base "$snap" "$cuts"/*.jsonl
