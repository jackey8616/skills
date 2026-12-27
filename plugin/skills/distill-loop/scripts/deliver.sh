#!/usr/bin/env bash
# Print the block a delivery reply ends with.
#
#   deliver.sh <document> <cold-read output|none> [<issue URL>]
#
# <document> is the document as delivered: the file at the user's path, or,
# for an issue, the draft its body came from. <cold-read output> is cold-read's
# pass.sh output, saved beside the draft; `none` when no read came back.
# <issue URL> is the issue's github.com URL, when it went to an issue.
#
# It refuses, with a line for each thing wrong, then `DELIVER refused` and
# exit status 1:
#   - a document check.sh doesn't pass;
#   - a cold-read output whose first line isn't pass.sh's `Cold read of
#     <path>.` line, whose second isn't its `COLD-READ sha256=<hex>`
#     fingerprint, or whose last isn't `COLD-READ guesses=<n>`;
#   - a cold-read output changed since pass.sh printed it: the sha256 of its
#     lines but the fingerprint's, each ended by a newline, isn't the
#     fingerprint;
#   - `none`, with a status line that says Ready to hand over;
#   - a document with a /goal line;
#   - an issue URL that isn't https://github.com/<owner>/<repo>/issues/<n>.
#
# Otherwise it prints, and exits 0:
#   1. the status line, as the document has it, from its `>`;
#   2. a blank line, then the cold read whole, as pass.sh printed it, or a
#      line saying it didn't happen;
#   3. a blank line, `To decide:`, then what the document holds under it;
#   4. a blank line, then `Where: <absolute path>`, or
#      `Where: issue #<n>, <URL>`.
#
# Inside a git repo, it also writes what it printed, byte for byte, to
# `.git/distill-loop/delivered.txt` in the repo the working directory is in
# (under its git directory, `git rev-parse --absolute-git-dir`), never in the
# working tree: an optional record of the last delivery. Evaluation collectors
# can also retain the unchanged stdout block and document bytes, validating
# both with these same checks before grading. Missing record != missing block.
# A second call replaces it; a refusal removes it, so it is there only when
# the last call printed a block. Outside a repo it writes nothing. A write
# that fails is said on stderr and changes neither the block nor the exit
# status. When DISTILL_LOOP_CAPTURE_TOKEN is supplied by an evaluator, it also
# emits an authenticated lifecycle receipt on stderr, bound to this invocation
# and working directory. This writes no file and never changes stdout.
# Exit status 2 for wrong usage, which leaves that file alone and
# writes nothing.
set -u

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 -I "$here/deliver.py" "$here/check.sh" "$@"
