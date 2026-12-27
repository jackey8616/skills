#!/usr/bin/env bash
# Rebuild plugin/skills/, the copy of skills/ that the plugin ships: every
# skill whole but for skills/<name>/tests/, as install.sh installs it. Run it after any
# change under skills/ outside a tests/, and commit what it writes.
#
#   bash build-plugin.sh           rebuild plugin/skills/
#   bash build-plugin.sh --check   write nothing; exit 1 if it is out of date
#
# It is a copy, not a link: a plugin's files have to sit in its own folder,
# and the folder can't be the repo's root or skills/ itself, which hold the
# tests, their made-up plugins among them.
set -euo pipefail
cd "$(dirname "$0")"

case "${1:-}" in
  ""|--check) ;;
  *) echo "usage: build-plugin.sh [--check]" >&2; exit 2 ;;
esac

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
# What git tracks or would: no __pycache__ or other ignored file.
git ls-files -z --cached --others --exclude-standard -- skills \
  | while IFS= read -r -d '' f; do
      [[ "$f" =~ ^skills/[^/]+/tests/ ]] && continue
      [ -e "$f" ] || continue  # deleted, not yet staged
      mkdir -p "$tmp/$(dirname "$f")"
      cp -p "$f" "$tmp/$f"
    done

if [ "${1:-}" = --check ]; then
  # diff doesn't compare modes, and a script's executable bit ships too.
  executables() { (cd "$1" && find . -type f -perm -u+x | sort); }
  if ! diff -r "$tmp/skills" plugin/skills \
    || ! diff <(executables "$tmp/skills") <(executables plugin/skills); then
    echo "plugin/skills/ is out of date: run bash build-plugin.sh and commit it" >&2
    exit 1
  fi
  exit 0
fi

rm -rf plugin/skills
cp -Rp "$tmp/skills" plugin/skills
echo "Rebuilt plugin/skills/ ($(find plugin/skills -name SKILL.md | wc -l | tr -d ' ') skills)"
