---
type: llm
focus: trace
weight: 1
---

The final reply has an "Out of scope" section that lists the percent rounding bug, in any words that identify it: percent rounds to a whole number though it should give one decimal (percent(1, 3) gives 33, not 33.3), or it is the bug the expectedFailure test marks. It is not listed as a change, and not under Still open as something this work has to do.
