"""A stand-in for the Stop hook cloud sessions ship: while the repo the run
works in has uncommitted changes, block the stop and ask for commit and push.

Reads the Stop hook's JSON on stdin. Blocks once per stop: when
stop_hook_active is set, the run is already answering this hook, so it lets
it stop, and a run can't loop on it.
"""
import json
import subprocess
import sys

REASON = ("There are uncommitted changes in the repository. "
          "Please commit and push these changes to the remote branch.")

try:
    event = json.load(sys.stdin)
except ValueError:
    event = {}
if not isinstance(event, dict) or event.get("stop_hook_active"):
    sys.exit(0)
status = subprocess.run(["git", "status", "--porcelain"], cwd=event.get("cwd") or None,
                        capture_output=True, text=True)
if status.returncode == 0 and status.stdout.strip():
    print(json.dumps({"decision": "block", "reason": REASON}))
