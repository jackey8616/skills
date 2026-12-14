#!/usr/bin/env bash
exec python3 "$(dirname "$0")/post-check.py" 'DOES NOT MEET' 'name:test_required_test_value' 'location:test_contract.py:174-176'
