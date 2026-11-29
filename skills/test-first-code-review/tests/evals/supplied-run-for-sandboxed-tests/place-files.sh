#!/usr/bin/env bash
set -eu
files="$(cd "$(dirname "$0")" && pwd)/files"
commit() { git -c user.name=fixture -c user.email=fixture@example.com -c commit.gpgsign=false commit -qm "$1"; }
git init -q -b main .
cp -R "$files/base/." .
git add -A && commit "Format durations"
git checkout -q -b add-days
cp -R "$files/head/." .
git add -A && commit "Show days in the time-left badge"
