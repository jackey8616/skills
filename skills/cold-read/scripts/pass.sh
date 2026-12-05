#!/usr/bin/env bash
# Pass a fresh reader's reply on, checked, as cold-read's reply.
#
#   pass.sh [--second] <document> <<'READ'
#   <the reader's whole reply>
#   READ
#
# Reads the reply on stdin. A read is a reply whose last line that isn't
# blank is `COLD-READ guesses=<n>`, with n a number, backticks around it or
# not. For a read it prints, in order, and exits 0:
#
#   1. `Cold read of <absolute path>.`, or with --second, `Cold read of
#      <absolute path>, by a second reader: the first returned no read.`;
#   2. `COLD-READ sha256=<hex>`, the output's fingerprint: the sha256 of every
#      other line it prints, each ended by a newline, so a copy changed after
#      it was printed no longer matches (distill-loop's deliver.sh checks it);
#   3. a blank line, then the reply verbatim, every line before its last;
#   4. its last line, `COLD-READ guesses=<n>`, without backticks.
#
# Anything else is refused: `PASS refused: <why>`, then, with --second,
# `COLD-READ unavailable reason=no-read`, and exit status 1. Exit status 2
# for wrong usage. Writes no file.
set -u
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 -I "$here/cold_read.py" pass "$@"
