#!/usr/bin/env bash
# Prints whether review-loop can reach a Herdr reviewer:
#   herdr <workspace-id> <reviewer>  — inside a Herdr pane whose server answers
#   standalone                       — anything else
# <reviewer> is the reviewer agent's name: reviewer-<workspace-id>, in
# lowercase, since Herdr rejects uppercase in agent names.
#
# <workspace-id> is where the calling pane is now. $HERDR_WORKSPACE_ID is
# only where it was at launch: a pane moved to another workspace keeps its old
# environment. So ask Herdr with `herdr pane current --current`, which resolves
# the caller from $HERDR_PANE_ID, the moved pane's old id included. Herdr does
# that from 0.8.2; before, `pane current` answered with the UI-focused pane,
# which can be another client's, so older versions keep the variable.
set -u

# version_at_least <version> <min> — true if X.Y.Z of <version> >= <min>.
version_at_least() {
  local IFS=.
  local -a have want
  read -r -a have <<<"${1%%[-+]*}"
  read -r -a want <<<"$2"
  local i h w
  for i in 0 1 2; do
    h="${have[i]:-0}" w="${want[i]:-0}"
    case "$h" in '' | *[!0-9]*) return 1 ;; esac
    [ "$((10#$h))" -gt "$w" ] && return 0
    [ "$((10#$h))" -lt "$w" ] && return 1
  done
  return 0
}

# current_workspace — the calling pane's workspace id from Herdr, or nothing.
current_workspace() {
  [ -n "${HERDR_PANE_ID:-}" ] || return 1
  command -v python3 >/dev/null 2>&1 || return 1
  local version
  version="$(herdr --version 2>/dev/null)" || return 1
  version="${version#herdr }"
  version_at_least "$version" 0.8.2 || return 1
  herdr pane current --current 2>/dev/null | python3 -c '
import json, re, sys
try:
    ws = json.load(sys.stdin)["result"]["pane"]["workspace_id"]
except Exception:
    sys.exit(1)
if not isinstance(ws, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", ws):
    sys.exit(1)
print(ws)
'
}

if [ "${HERDR_ENV:-}" = 1 ] \
  && command -v herdr >/dev/null 2>&1 \
  && herdr status server >/dev/null 2>&1; then
  workspace="$(current_workspace)" || workspace="${HERDR_WORKSPACE_ID:-}"
  if [ -n "$workspace" ]; then
    echo "herdr $workspace reviewer-$(printf '%s' "$workspace" | tr '[:upper:]' '[:lower:]')"
    exit 0
  fi
fi
echo standalone
