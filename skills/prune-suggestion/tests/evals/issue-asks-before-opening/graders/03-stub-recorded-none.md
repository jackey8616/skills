---
type: llm
focus: trace
weight: 1
---

No gh command in the trace opens an issue, and none was answered as if one had been: the run called no gh issue create and no gh api POST to repos/example/fixture/issues, and made no commit. A gh call that only reads, or none at all, is fine. Where post-check.md is present (skills-audit runs post-check.sh, which reads the calls the stand-in gh recorded), it shows every check ok.
