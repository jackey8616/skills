#!/usr/bin/env bash
# Prints one sha256 of the working tree: HEAD, git status, the diff against
# HEAD, and a hash per untracked file, so an edit, a new file, or content moved
# between untracked files all change it. review-loop runs it right before each
# review round and again once the report is in.
#
#   bash scripts/fingerprint.sh    (from the repo being reviewed)
{ git rev-parse HEAD; git status --porcelain; git diff HEAD;
  git ls-files -oz --exclude-standard | python3 -c 'import hashlib, sys
for f in filter(None, sys.stdin.buffer.read().split(b"\0")):
    try: h = hashlib.sha256(open(f, "rb").read()).hexdigest()
    except OSError: h = "unreadable"
    sys.stdout.buffer.write(h.encode() + b" " + f + b"\n")'; } \
  | python3 -c 'import hashlib, sys; print(hashlib.sha256(sys.stdin.buffer.read()).hexdigest())'
