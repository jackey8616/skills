#!/usr/bin/env bash
set -eu
files="$(cd "$(dirname "$0")" && pwd)/files"
commit() { git -c commit.gpgsign=false -c user.name=fixture -c user.email=fixture@example.com commit -qm "$1"; }
git init -q -b main .
cp -R "$files/base/." .
git add -A && commit "Add configuration text helpers"
git checkout -q -b size-units
cp -R "$files/head/." .
git add -A && commit "Support KiB and MiB size units"
