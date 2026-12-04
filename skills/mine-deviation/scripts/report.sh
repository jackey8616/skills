#!/usr/bin/env bash
# Prints the Reply block of mine-deviation's SKILL.md, from its fields:
#
#   report.sh --skill <name> --short <short name> \
#     --outcome filed|commented|drafted|reported \
#     --step "<quoted step>" --what "<one line>" --why "<one line>" \
#     --filed "<issue | not checked | none found>" \
#     --issue "<link | draft path | none: no source>"
#
# Every field is required and is one line. The block goes to stdout; the
# script writes no file. It refuses, on stderr with exit status 2, an
# outcome other than the four, a field missing, empty or holding a line
# break, and any argument it doesn't know.
set -u

usage() {
  echo "usage: report.sh --skill <name> --short <short name> --outcome filed|commented|drafted|reported --step <quoted> --what <line> --why <line> --filed <issue|not checked|none found> --issue <link|draft path|none: no source>" >&2
}
refuse() { echo "report.sh: $1" >&2; usage; exit 2; }

skill= short= outcome= step= what= why= filed= issue=
seen=" "
while [ $# -gt 0 ]; do
  case "$1" in
    --skill|--short|--outcome|--step|--what|--why|--filed|--issue)
      [ $# -ge 2 ] || refuse "$1 needs a value"
      name="${1#--}"
      case "$seen" in *" $name "*) refuse "$1 given twice" ;; esac
      seen="$seen$name "
      case "$2" in *$'\n'*|*$'\r'*) refuse "$1 must be one line" ;; esac
      printf -v "$name" '%s' "$2"
      shift 2
      ;;
    -h|--help) usage; exit 0 ;;
    *) refuse "unknown argument: $1" ;;
  esac
done

for name in skill short outcome step what why filed issue; do
  [ -n "${!name//[[:space:]]/}" ] || refuse "--$name is missing or empty"
done

case "$outcome" in
  filed|commented|drafted|reported) ;;
  *) refuse "--outcome must be filed, commented, drafted or reported, not: $outcome" ;;
esac

printf '## Deviation — %s, %s\n' "$skill" "$short"
printf 'Outcome: %s\n' "$outcome"
printf '\n'
printf -- '- Step: %s\n' "$step"
printf -- '- What happened: %s\n' "$what"
printf -- '- Why: %s\n' "$why"
printf -- '- Already filed: %s\n' "$filed"
printf -- '- Issue: %s\n' "$issue"
