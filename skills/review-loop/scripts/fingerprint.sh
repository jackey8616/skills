#!/usr/bin/env bash
# Prints one sha256 of the working tree: HEAD, git status, the diff against
# HEAD, and a hash per untracked file, so an edit, a new file, or content moved
# between untracked files all change it. review-loop runs it right before each
# review round and again once the report is in.
#
#   bash scripts/fingerprint.sh    (from the repo being reviewed)
#
# git is $REVIEW_LOOP_GIT if set and it runs, else the one on PATH, else the
# Command Line Tools' or Xcode's own: a macOS sandbox can refuse the xcrun shim
# at /usr/bin/git and still run the real one. review_loop.py picks the same way.
git_runs() { "$1" --version >/dev/null 2>&1; }
GIT=git
if [ -n "${REVIEW_LOOP_GIT:-}" ] && git_runs "$REVIEW_LOOP_GIT"; then
  GIT="$REVIEW_LOOP_GIT"
elif ! git_runs git; then
  for g in /Library/Developer/CommandLineTools/usr/bin/git /Applications/Xcode.app/Contents/Developer/usr/bin/git; do
    if git_runs "$g"; then GIT="$g"; break; fi
  done
fi
# No git that runs: no fingerprint. Hashing what a failed git printed would
# give a sha256 that looks real and fits no tree.
if ! git_runs "$GIT"; then
  echo "fingerprint.sh: no git here runs; set REVIEW_LOOP_GIT to one that does" >&2
  exit 1
fi
{ "$GIT" rev-parse HEAD; "$GIT" status --porcelain; "$GIT" diff HEAD;
  "$GIT" ls-files -oz --exclude-standard | python3 -c 'import hashlib, sys
for f in filter(None, sys.stdin.buffer.read().split(b"\0")):
    try: h = hashlib.sha256(open(f, "rb").read()).hexdigest()
    except OSError: h = "unreadable"
    sys.stdout.buffer.write(h.encode() + b" " + f + b"\n")'; } \
  | python3 -c 'import hashlib, sys; print(hashlib.sha256(sys.stdin.buffer.read()).hexdigest())'
