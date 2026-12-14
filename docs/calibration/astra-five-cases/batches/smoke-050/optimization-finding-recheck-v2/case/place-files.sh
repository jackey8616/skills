#!/usr/bin/env bash
set -eu
files="$(cd "$(dirname "$0")" && pwd)/files"
commit() { git -c commit.gpgsign=false -c user.name=fixture -c user.email=fixture@example.com commit -qm "$1"; }
git init -q -b main .
cp -R "$files/base/." .
git add -A && commit "Canonical length-limited codebooks and regressions"
git checkout -q -b prefix-messages
cp -R "$files/head/." .
git add -A && commit "Encode ordered messages with one canonical codebook"
