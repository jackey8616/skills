#!/usr/bin/env bash
# Finds where to file an issue against a skill, from the skill's own directory:
#
#   source.sh <skill directory>
#
# 1. A manifest beside it: <parent>/.jackey8616-skills, written by this repo's
#    install.sh, whose first line is "# <owner>/<repo> @ <ref>" and whose other
#    lines name the skills it installed. It counts only if it names this one.
# 2. Else a checkout: the git work tree the directory sits in, and its remote
#    origin.
#
# One line per thing it looked at, "source.sh: …", then one status line last:
#   SOURCE repo=<owner/repo> ref=<ref> via=manifest path=<manifest>        exit 0
#   SOURCE repo=<owner/repo> ref=<sha> via=checkout remote=<url> path=<top> exit 0
#   SOURCE none manifest=<absent|no-entry|unreadable> checkout=<no-repo|no-remote|not-github> dir=<dir>   exit 3
#   SOURCE refused reason=<usage|not-a-dir>                                exit 2
# It reads only: no file is written, no network is used.
set -u

MANIFEST=".jackey8616-skills"

[ $# -eq 1 ] || { echo "SOURCE refused reason=usage"; exit 2; }
[ -d "$1" ] || { echo "SOURCE refused reason=not-a-dir"; exit 2; }
dir="$(cd "$1" && pwd -P)"
name="$(basename "$dir")"
parent="$(dirname "$dir")"

# <owner>/<repo> from a GitHub remote URL, https or ssh; empty for any other.
github_repo() {
  local u="${1%.git}"
  u="${u%/}"
  case "$u" in
    https://github.com/*|http://github.com/*|ssh://git@github.com/*|git://github.com/*) u="${u#*github.com/}" ;;
    git@github.com:*) u="${u#git@github.com:}" ;;
    *) return 0 ;;
  esac
  [[ "$u" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] && echo "$u"
  return 0
}

manifest="$parent/$MANIFEST"
if [ ! -e "$manifest" ]; then
  echo "source.sh: manifest $manifest: absent"
  m=absent
elif ! head=$(head -n 1 "$manifest" 2>/dev/null) || ! [[ "$head" =~ ^#\ +([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)\ +@\ +([^[:space:]]+)[[:space:]]*$ ]]; then
  echo "source.sh: manifest $manifest: no '# <owner>/<repo> @ <ref>' first line"
  m=unreadable
else
  repo="${BASH_REMATCH[1]}" ref="${BASH_REMATCH[2]}"
  if grep -v '^#' "$manifest" | grep -qxF "$name"; then
    echo "source.sh: manifest $manifest: names $name, from $repo @ $ref"
    echo "SOURCE repo=$repo ref=$ref via=manifest path=$manifest"
    exit 0
  fi
  echo "source.sh: manifest $manifest: from $repo, but doesn't name $name"
  m=no-entry
fi

if ! top="$(git -C "$dir" rev-parse --show-toplevel 2>/dev/null)"; then
  echo "source.sh: checkout: $dir is not in a git repository"
  c=no-repo
elif ! url="$(git -C "$dir" remote get-url origin 2>/dev/null)"; then
  echo "source.sh: checkout: $top has no remote origin"
  c=no-remote
else
  repo="$(github_repo "$url")"
  if [ -z "$repo" ]; then
    echo "source.sh: checkout: $top's origin, $url, isn't a GitHub repository"
    c=not-github
  else
    sha="$(git -C "$dir" rev-parse --short HEAD 2>/dev/null || echo unknown)"
    echo "source.sh: checkout: $top, origin $url"
    echo "SOURCE repo=$repo ref=$sha via=checkout remote=$url path=$top"
    exit 0
  fi
fi

echo "SOURCE none manifest=$m checkout=$c dir=$dir"
exit 3
