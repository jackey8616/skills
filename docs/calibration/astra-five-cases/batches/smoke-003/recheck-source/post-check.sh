#!/usr/bin/env bash
exec python3 "$(dirname "$0")/post-check.py" 'DOES NOT MEET' 'location:test_contract.py:39-39' 'location:test_contract.py:60-60'
