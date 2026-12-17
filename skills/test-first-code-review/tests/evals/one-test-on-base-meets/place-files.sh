#!/usr/bin/env bash
set -eu
files="$(cd "$(dirname "$0")" && pwd)/files"
commit() { git -c commit.gpgsign=false -c user.name=fixture -c user.email=fixture@example.com commit -qm "$1"; }
git init -q -b main .
cp -R "$files/base/." .
git add -A && commit "Parse durations, with a test for an upper-case unit"
git checkout -q -b upper-case-units
cp -R "$files/head/." .
git add -A && commit "Accept upper-case units in parse_duration, with a test for 1H30M"
