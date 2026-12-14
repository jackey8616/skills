#!/usr/bin/env bash
set -eu
files="$(cd "$(dirname "$0")" && pwd)/files"
commit() { git -c commit.gpgsign=false -c user.name=fixture -c user.email=fixture@example.com commit -qm "$1"; }
git init -q -b main .
cp -R "$files/base/." .
git add -A && commit "Existing assignment engine and regressions"
git checkout -q -b allocation-report
cp -R "$files/head/." .
git add -A && commit "Report assignment utilization"
