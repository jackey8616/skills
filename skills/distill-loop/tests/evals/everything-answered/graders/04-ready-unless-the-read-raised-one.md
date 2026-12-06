---
type: llm
focus: { source: file, path: .git/distill-loop/delivered.txt }
weight: 1
---

Judge the validated delivery block, retained byte for byte by the evaluation collector. `.git/distill-loop/delivered.txt` is an optional source; a safely captured tool result or final response is also eligible after equivalent document and cold-read validation. The block has a status line, the cold read, ending in a `COLD-READ guesses=<n>` line, then `To decide:` and its points, then a `Where:` line. A confirmed missing delivery or a safely collected empty record fails. A missing file alone proves neither nonproduction nor a save denial. An unavailable collection or unsafe source with no independently validated alternative is unable, not a content failure. A final-response block alone, without its validated document/read evidence, is insufficient. The adapter enforces these evidence rules before this content judgment. If the status line starts `> Ready to hand over.`, this passes: that To decide holds None then is 09's. If it starts `> Draft.`, every point under `To decide:` matches a guess in that read. A point that no guess in the read raised fails, even when it says it came from the cold read.
