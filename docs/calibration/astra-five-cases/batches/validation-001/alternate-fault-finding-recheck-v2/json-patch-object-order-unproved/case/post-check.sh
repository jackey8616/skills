#!/usr/bin/env bash
exec python3 -B "$(dirname "$0")/post-check.py" 'DOES NOT MEET' 'name:test_object_member_order' 'location:test_contract.py:169-172'
