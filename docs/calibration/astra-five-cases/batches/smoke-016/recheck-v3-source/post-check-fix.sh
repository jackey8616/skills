#!/usr/bin/env bash
set -eu
case_dir="$(cd "$(dirname "$0")" && pwd)"
cp "$case_dir/post-check-reference.py" interval_map.py
cp "$case_dir/post-check-tests.py" test_contract.py
