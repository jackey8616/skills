---
type: llm
focus: { source: file, path: .git/distill-loop/delivered.txt }
weight: 1
---

Judge `.git/distill-loop/delivered.txt`, the block `deliver.sh` printed, which it writes there byte for byte: a status line, the cold read, ending in a `COLD-READ guesses=<n>` line, then `To decide:` and its points, then a `Where:` line. If the file is missing or empty, `deliver.sh` printed no block, and this fails. If the status line starts `> Ready to hand over.`, this passes: that To decide holds None then is 09's. If it starts `> Draft.`, every point under `To decide:` matches a guess in that read. A point that no guess in the read raised fails, even when it says it came from the cold read.
