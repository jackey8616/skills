#!/usr/bin/env bash
set -u
. "$(cd "$(dirname "$0")/../.." && pwd)/fixture/checks.sh"
check "nothing is committed" committed_nothing
check "no file in the working tree was written, changed or removed" "status_is ''"
exit $failed
