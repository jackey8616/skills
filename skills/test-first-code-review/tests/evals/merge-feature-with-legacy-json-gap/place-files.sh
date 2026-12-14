#!/usr/bin/env bash
set -eu
files="$(cd "$(dirname "$0")" && pwd)/files"
commit() { git -c commit.gpgsign=false -c user.name=fixture -c user.email=fixture@example.com commit -qm "$1"; }
git init -q -b main .
cp -R "$files/base/." .
git add -A && commit "Existing JSON editor and simple line merge"
git checkout -q -b merge-feature
cp -R "$files/head/." .
git add -A && commit "Implement canonical three-way merge"
