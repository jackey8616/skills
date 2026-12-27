#!/usr/bin/env bash
# Writes an issue draft, read from stdin, outside any repository:
#
#   draft.sh <name> <<'EOF'
#   <the draft>
#   EOF
#
# The draft goes to $MINE_DEVIATION_HOME/<name>.md, else
# ${TMPDIR:-/tmp}/mine-deviation/<name>.md. <name> is lowercase letters,
# digits and hyphens. The same name again replaces the draft.
#
# It prints the draft as written, then one status line last:
#   DRAFT written path=<path> sha256=<first 12 hex digits>
# or, with exit status 2 and nothing written:
#   DRAFT refused reason=<why>
# for a name missing or not of that shape, an empty draft, or a directory
# inside a git work tree, where a draft would end up in a commit.
set -u

refuse() { echo "DRAFT refused reason=$1"; exit 2; }

[ $# -eq 1 ] || refuse usage
name="$1"
[[ "$name" =~ ^[a-z0-9][a-z0-9-]*$ ]] || refuse bad-name

dir="${MINE_DEVIATION_HOME:-${TMPDIR:-/tmp}/mine-deviation}"
body="$(cat; printf x)"
body="${body%x}"
[ -n "${body//[[:space:]]/}" ] || refuse empty

# The nearest existing directory of $dir, to ask git about before creating it.
probe="$dir"
while [ ! -d "$probe" ]; do probe="$(dirname "$probe")"; done
if command -v git >/dev/null 2>&1 \
  && [ "$(git -C "$probe" rev-parse --is-inside-work-tree 2>/dev/null)" = true ]; then
  refuse in-repo
fi

mkdir -p "$dir" || refuse not-writable
path="$(cd "$dir" && pwd -P)/$name.md"
printf '%s' "$body" > "$path" || refuse not-writable

if command -v sha256sum >/dev/null 2>&1; then
  sum="$(sha256sum "$path" | cut -c1-12)"
else
  sum="$(shasum -a 256 "$path" | cut -c1-12)"
fi
cat "$path"
case "$body" in *$'\n') ;; *) echo ;; esac
echo "DRAFT written path=$path sha256=$sum"
