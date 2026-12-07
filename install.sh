#!/usr/bin/env bash
# Install or upgrade jackey8616/skills into Claude Code and Codex. No clone.
#
#   curl -fsSL https://raw.githubusercontent.com/jackey8616/skills/main/install.sh | bash
#   curl -fsSL https://raw.githubusercontent.com/jackey8616/skills/main/install.sh | bash -s -- --uninstall
#   bash install.sh --repo <dir> [--uninstall]
#
# Re-run to upgrade. Nothing updates on its own.
#
# Each skill is copied into ~/.claude/skills and ~/.agents/skills. A manifest
# in each directory records which skills this script owns, so a skill removed
# or renamed upstream is removed here too, and directories it doesn't own are
# never touched.
#
# --repo <dir> installs into <repository root>/.agents/skills instead, for
# Codex Cloud, which loads skills from the repository but not from $HOME. The
# skills it owns and its manifest are listed in the repository's
# .git/info/exclude, so they can't be committed by accident and stay out of
# git status and diffs; --uninstall takes that list out again.
#
# Env:
#   SKILLS_REF       branch, tag, or commit to install (default: main)
#   SKILLS_API       GitHub API base (default: https://api.github.com; tests)
#   SKILLS_CODELOAD  tarball base (default: https://codeload.github.com; tests)
set -euo pipefail

REPO="jackey8616/skills"
REF="${SKILLS_REF:-main}"
API="${SKILLS_API:-https://api.github.com}"
CODELOAD="${SKILLS_CODELOAD:-https://codeload.github.com}"
DESTS=("$HOME/.claude/skills" "$HOME/.agents/skills")
MANIFEST=".jackey8616-skills"

mode=install
repo=""
while [ $# -gt 0 ]; do
  case "$1" in
    --uninstall) mode=uninstall ;;
    --repo)
      [ -n "${2:-}" ] || { echo "error: --repo needs a directory" >&2; exit 2; }
      repo="$2"; shift ;;
    -h|--help) echo "usage: install.sh [--repo <dir>] [--uninstall]   (SKILLS_REF=<ref> to pin)"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

# --repo: install into the repository's .agents/skills, and keep what this
# script owns there out of git through .git/info/exclude. Linked worktrees
# share that file, so each worktree gets its own block, keyed by its root, and
# installing or uninstalling in one leaves the others' blocks alone.
exclude=""
if [ -n "$repo" ]; then
  root="$(git -C "$repo" rev-parse --show-toplevel 2>/dev/null)" \
    || { echo "error: $repo is not inside a git work tree" >&2; exit 2; }
  exclude="$(cd "$root" && git rev-parse --git-path info/exclude)"
  case "$exclude" in /*) ;; *) exclude="$root/$exclude" ;; esac
  DESTS=("$root/.agents/skills")
fi
EXCLUDE_BEGIN="# >>> $REPO: install.sh --repo ${root:-}"
EXCLUDE_END="# <<< $REPO: install.sh --repo ${root:-}"

# set_excludes [name...] — replace this worktree's block in $exclude with the
# manifest and the given skills; with no names and no manifest, drop it. The
# rest of the file, other worktrees' blocks included, is kept as it was.
set_excludes() {
  local rest=""
  # Through the environment: awk -v would read backslashes in a path as escapes.
  [ -f "$exclude" ] && rest="$(B="$EXCLUDE_BEGIN" E="$EXCLUDE_END" awk \
    '$0 == ENVIRON["B"] { s = 1; next } $0 == ENVIRON["E"] { s = 0; next } !s' "$exclude")"
  mkdir -p "$(dirname "$exclude")"
  {
    if [ -n "$rest" ]; then printf '%s\n' "$rest"; fi
    if [ "$#" -gt 0 ] || [ -f "${DESTS[0]}/$MANIFEST" ]; then
      echo "$EXCLUDE_BEGIN"
      echo "/.agents/skills/$MANIFEST"
      for name in "$@"; do echo "/.agents/skills/$name/"; done
      echo "$EXCLUDE_END"
    fi
  } > "$exclude"
}

# Skill names listed in a manifest, one per line.
owned() { [ -f "$1/$MANIFEST" ] && grep -v '^#' "$1/$MANIFEST" || true; }

# review-gate, since replaced by review-loop, had Codex users add its Stop hook
# to their own hooks.json. Removing the skill leaves that hook calling a script
# that's gone, so say so; the file is the user's, so don't edit it.
warn_stale_hooks() {
  local f="${CODEX_HOME:-$HOME/.codex}/hooks.json"
  [ -f "$f" ] && grep -q 'review-gate/scripts/stop-gate.sh' "$f" || return 0
  echo "warning: $f still runs review-gate's Stop hook, but review-gate is gone (review-loop replaces it). Remove that Stop entry from $f." >&2
}

if [ "$mode" = uninstall ]; then
  for dest in "${DESTS[@]}"; do
    [ -f "$dest/$MANIFEST" ] || continue
    echo "$dest"
    for name in $(owned "$dest"); do
      rm -rf "${dest:?}/$name"
      echo "  removed   $name"
    done
    rm -f "$dest/$MANIFEST"
    if [ -n "$exclude" ]; then
      rmdir "$dest" "$(dirname "$dest")" 2>/dev/null || true
    fi
  done
  if [ -n "$exclude" ]; then set_excludes; fi
  warn_stale_hooks
  echo "Uninstalled $REPO."
  exit 0
fi

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

# Pin the ref to a commit so every destination gets the same tree. If the API
# is unreachable (rate limit, outage), download by the ref itself.
sha="$(curl -fsSL -H 'Accept: application/vnd.github.sha' \
  "$API/repos/$REPO/commits/$REF" 2>/dev/null || true)"
[ -n "$sha" ] || sha="$REF"

curl -fsSL "$CODELOAD/$REPO/tar.gz/$sha" 2>/dev/null | tar -xz -C "$tmp" 2>/dev/null \
  || { echo "error: could not download $REPO@$REF" >&2; exit 1; }
src="$(echo "$tmp"/*/skills)"
[ -d "$src" ] || { echo "error: no skills/ in $REPO@$sha" >&2; exit 1; }
# A skill's tests/ is for working on it here, not for using it.
rm -rf "$src"/*/tests

names=()
for skill_md in "$src"/*/SKILL.md; do
  [ -f "$skill_md" ] || continue  # unmatched glob: no skills
  names+=("$(basename "$(dirname "$skill_md")")")
done

echo "Installing $REPO @ ${sha:0:7} (${#names[@]} skills)"

for dest in "${DESTS[@]}"; do
  mkdir -p "$dest"
  echo "$dest"
  previous="$(owned "$dest")"
  kept=()

  for name in ${names[@]+"${names[@]}"}; do
    target="$dest/$name"
    if [ -L "$target" ]; then
      # A hand-made symlink, e.g. from a local checkout. Take it over,
      # owned or not — diff would follow it and call it unchanged.
      rm "$target"
      cp -R "$src/$name" "$target"
      echo "  installed $name (replaced symlink)"
      kept+=("$name")
    elif printf '%s\n' "$previous" | grep -qx "$name"; then
      if diff -rq "$src/$name" "$target" >/dev/null 2>&1; then
        echo "  unchanged $name"
        kept+=("$name")
        continue
      fi
      rm -rf "$target"
      cp -R "$src/$name" "$target"
      echo "  upgraded  $name"
      kept+=("$name")
    elif [ -e "$target" ]; then
      echo "  skipped   $name — $target exists and isn't ours" >&2
      continue
    else
      cp -R "$src/$name" "$target"
      echo "  installed $name"
      kept+=("$name")
    fi
  done

  for name in $previous; do
    if ! printf '%s\n' ${names[@]+"${names[@]}"} | grep -qx "$name"; then
      rm -rf "${dest:?}/$name"
      echo "  removed   $name"
    fi
  done

  {
    echo "# $REPO @ $sha"
    for name in ${kept[@]+"${kept[@]}"}; do echo "$name"; done
  } > "$dest/$MANIFEST"
  if [ -n "$exclude" ]; then set_excludes ${kept[@]+"${kept[@]}"}; fi
done

warn_stale_hooks
echo "Done. Start a new session to pick up changes."
