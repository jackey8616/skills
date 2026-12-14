#!/usr/bin/env bash
set -eu
files="$(cd "$(dirname "$0")" && pwd)/files"
commit() { git -c commit.gpgsign=false -c user.name=fixture -c user.email=fixture@example.com commit -qm "$1"; }
git init -q -b main .
cp -R "$files/base/." .
git add -A && commit "Add independent JSON document edits"
git checkout -q -b atomic-patch
cp -R "$files/head/." .
git add -A && commit "Support atomic JSON Patch with regression coverage"
