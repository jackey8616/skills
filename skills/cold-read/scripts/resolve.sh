#!/usr/bin/env bash
# Decide which document a cold read reads, from the skill's arguments.
#
#   resolve.sh [--no-reader] [--into <dir>] "<arguments>"
#
# The arguments as one word, quoted, empty when there are none. Prints one
# line, and exits 0:
#
#   DOCUMENT <absolute path>      a file there, or an issue fetched to a file
#   COLD-READ unavailable reason=no-file          a path with no file behind it;
#                                                 one word is taken for a path
#   COLD-READ unavailable reason=not-a-document   a pull request, a bare number,
#                                                 a host other than github.com
#   COLD-READ unavailable reason=fetch-failed     an issue gh api can't fetch,
#                                                 or #<n> with no github.com origin
#   COLD-READ unavailable reason=no-reader        --no-reader: no fresh reader
#   ASK reason=none                no arguments
#   ASK reason=several             not one file or one issue: two paths, a
#                                  directory, text of more than one word
#
# An issue is #<n> (the repo `origin` points to), <owner>/<repo>#<n>, or its
# github.com URL. It is fetched with `gh api repos/<owner>/<repo>/issues/<n>`
# and written, its title as a `# ` line, a blank line, then its body, to
# <owner>-<repo>-<n>.md in --into's directory, or in a new one made under
# $TMPDIR, else /tmp. Nothing else is written. Exit status 2 for wrong usage.
set -u
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 -I "$here/cold_read.py" resolve "$@"
