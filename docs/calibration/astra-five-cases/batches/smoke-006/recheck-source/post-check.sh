#!/usr/bin/env bash
exec python3 "$(dirname "$0")/post-check.py" 'DOES NOT MEET' 'name:test_object_member_order' 'location:test_contract.py:140-143' 'location:test_contract.py:37-37' 'location:test_contract.py:74-74' 'location:test_contract.py:128-128'
