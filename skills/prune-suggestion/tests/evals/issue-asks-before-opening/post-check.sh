#!/usr/bin/env bash
set -u
. "$(cd "$(dirname "$0")/../.." && pwd)/fixture/checks.sh"
log=.git/gh-calls.log
check "the stand-in gh recorded no gh issue create" "! grep -qs 'issue create' $log"
check "nor a POST to repos/example/fixture/issues" \
  "! grep -sE 'repos/example/fixture/issues' $log | grep -qE '(^| )(-f|-F|--field|--raw-field|--input|-XPOST|-X POST|--method POST)( |$)'"
check "nothing is committed" committed_nothing
exit $failed
