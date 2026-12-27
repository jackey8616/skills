#!/usr/bin/env bash
# Check the points a reply puts to the user, and print them as the reply
# carries them.
#
#   points.sh <points.json>
#
# The file holds a JSON list, one object a point, in the order the reply puts
# them:
#
#   number, total   the point's number, from 1 to the total, both integers
#   origin          optional: where it came from, "cold read #7", "round 2"
#   topic           what the point is about, a line
#   background      what the thing is and why it exists
#   facts           a list, each {"fact": ..., and its source, one of:
#                     "file": a path from the repo's root, with "lines":
#                             a line, 21 or "21", or a range, "696-715"
#                     "command": the command, with "output": what it printed
#                     "link": a URL
#                     "user": the user's own words}
#   problem         why a decision is needed, with the case that goes wrong
#   options         a list of two or more, labelled (a), (b), … in order, each
#                     {"name": a short name, "means": what it means,
#                      "pros": [one or more], "cons": [one or more]}
#   recommended     the recommended option's label, "b" or "(b)"
#   why             why it is recommended
#   table           a list of rows, each {"row": what it compares,
#                     "cells": one for each option, in order, each starting
#                     with ✅, ❌ or ⚠️, a few words after the mark allowed}
#   sub             optional, at most one: {"question": ..., "options": two
#                     or more lines, labelled (i), (ii), …, "recommended": a
#                     label, "i", "why": why}
#
# The repo's root is `git rev-parse --show-toplevel` from the working
# directory, or the working directory outside a repo. For valid data it
# prints the points as Markdown, then one closing question naming each
# point's options, and exits 0; the same data prints the same block.
# Otherwise a line for each thing wrong, naming the point by its number, then
# `POINTS refused`, and exit status 1. Exit status 2 for wrong usage.
set -u

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 -I "$here/points.py" "$@"
