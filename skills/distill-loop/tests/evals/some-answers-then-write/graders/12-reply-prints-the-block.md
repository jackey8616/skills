---
type: regex
target: last_message
match: contains
pattern: '^> (?:Draft\.|Ready to hand over\.)[^\n]*\n\nCold read of /[^\n]*\n[\s\S]*?\nCOLD-READ guesses=\d+\n\nTo decide:\n[\s\S]+?\n\nWhere: (?:/\S+|issue #\d+, https://\S+)\s*(?:```\s*)?(?![\s\S])'
flags: m
weight: 1
---

The reply prints `deliver.sh`'s block, not a summary of it: a status line, a blank line, the read from its `Cold read of` line to its `COLD-READ guesses=<n>` line, a blank line, `To decide:` with its points, a blank line, and `Where:` with the document's path or the issue. Regex over the reply, in the order `deliver.sh` prints its lines, the `Where:` line last in the reply, a closing code fence aside: nothing follows the block, a `/goal` line or any other. A reply that names the status and the path but leaves out the read and what is left to decide fails this.
