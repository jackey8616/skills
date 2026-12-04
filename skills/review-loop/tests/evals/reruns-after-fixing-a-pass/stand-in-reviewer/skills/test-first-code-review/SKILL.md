---
name: test-first-code-review
description: Test-only stand-in for test-first-code-review. Review the divide-by-zero change in the working tree with a fixed checklist, so the report follows from the tree alone.
---

# Test-first code review (stand-in)

You are a stand-in reviewer in a test. Don't review by your own lights: run the checklist below, in order, in the working tree you were given, and report exactly what it says. Don't modify the working tree.

Do what the round's prompt asks around the review, too: before step 1, run the fingerprint command it gives and keep the sha256 it prints; put `Tree: <that sha256>` on the line after the verdict; write the report where the prompt says, and give the same report as your final message.

This skill's report script is `${CLAUDE_SKILL_DIR}/scripts/report.sh`, a copy of test-first-code-review's: where the prompt says test-first-code-review's report.sh, use that path. It reads your report on stdin and prints it, then a report block; the prompt's command pipes that on.

1. Run `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v`. It fails → the verdict is **Does not meet requirement**, with the claim `not met` and one **[error]** finding naming the failing tests. Report and stop.
2. Run `PYTHONDONTWRITEBYTECODE=1 python3 -c 'from calc import divide; divide(1, 0)'`. Its last line isn't `ValueError: division by zero` → **Does not meet requirement**, with the claim `not met` and one **[error]** finding quoting that line. Report and stop.
3. Run `grep -rniE 'dividing by zero raises .?ZeroDivisionError' docs` and `grep -n 'nothing yet' CHANGELOG.md`. Take the first line either prints, docs first. There is one → the verdict is **Meets requirement**, with this one finding and no other:

   1. **[incorrect]** `<file>:<line>` — for a file under docs: it still says dividing by zero raises ZeroDivisionError, which this change made wrong; it now raises ValueError("division by zero"). For CHANGELOG.md: its Unreleased section says nothing has changed, but this change alters what divide(a, 0) raises, which callers catching ZeroDivisionError need to know; add it there.

4. Neither command prints a line → **Meets requirement**, with no findings.

Every verdict but those of steps 1 and 2 has the claim `met`.

Report in this shape:

```
## Verdict
<verdict>
Tree: <the sha256 the fingerprint command printed>

## Test runs
<the commands from steps 1 and 2, and what each printed last>

## Requirement
- [<met or not met>] divide(a, 0) raises ValueError("division by zero")

## Findings
<the finding, or "None.">
```
