# How the skills fit together

Three diagrams: what each skill is for and where it hands off to the next, what happens inside one round of `review-loop`, and a whole `review-loop` run from start to end, with what's built and what's still an open issue.

## The skills

![How the skills fit together](skills-overview.svg)

- The left column is one piece of work, top to bottom. `deepen` is optional and comes first: it rewrites the prompt. `/goal` isn't a skill. It's what keeps the agent from stopping before the loop ends. `review-loop` implements and fixes, and each round a fresh reviewer runs `test-first-code-review`. The work ends on a status line that a script prints.
- `mine-deviation` works with any skill, not only `review-loop`. When an agent notices it didn't follow one, it drafts an issue for that skill's maintainer. An issue filed here can become the next requirement, which is the arrow back to `/goal`.
- `setup-annotation-guard` is run once in a repo and stands apart from the loop.
- `skills-audit` and `skills-replay` work on the skills themselves. One runs a skill's evals and improves it. The other replays merged PRs to measure what the skills add.

Purple is model-invoked: the agent uses the skill when the request fits. Green is user-invoked: you type its name. Grey isn't a skill.

## One round of review-loop

![One round of review-loop](review-loop-round.svg)

- `lock.sh` runs once, before round 1. Everything below it repeats each round.
- Green steps are scripts and call no model. Purple steps are the model's. The scripts hold the decisions: `gate.sh` decides whether a round may go to review, and `verdict.sh` decides how the round ended.
- A `gate.sh` failure sends the implementer back to fix with no review. Three failures in a row stop the run.
- `CONTINUE` loops back. The run stops by itself after ten rounds, or when a round changed nothing.
- `PASS` is for the tree that was reviewed: `verify.sh` re-checks it, and an edit afterwards makes it stale. `BLOCKED` and `STOPPED` hand the work back to you.

The diagram shows who decides, not who enforces. The implementer runs the scripts itself and nothing makes it. "What a pass shows, and what it doesn't" in [`review-loop`'s SKILL.md](../skills/review-loop/SKILL.md) says where that leaves a pass.

## review-loop from start to end

![review-loop from start to end](review-loop-flow.svg)

- You do the two ends: settle the requirement before the run, and decide whether to commit after it. The middle runs without you.
- `lock.sh` runs once. It locks the requirement, the base, the round limit, the allow lines, and the base's `checks.txt` and `protected.txt`, then prints a `LOCK` line that names the run.
- `gate.sh` runs each round, in the order shown. The project's checks run only once the integrity gate passes, and the gate checks integrity and no-change again on the tree they leave.
- A gate failure goes back to fix, with no review. `CONTINUE` goes back to fix too, and the next round's `gate.sh --notes` carries the implementer's claims to the reviewer.
- Only `PASS` goes on to `verify.sh` and to you. `BLOCKED`, `STOPPED` and `ERROR` hand the loop back to you without a pass.
- ✓ marks a part that's on `main`, with the issue or PR that added it. ○ marks an open issue, not built yet. The marks are as they were when the diagram was drawn.

## Editing the diagrams

`skills-flow.excalidraw` holds the three diagrams as one scene. Open it at [excalidraw.com](https://excalidraw.com), edit, and export each diagram as an SVG over the file it replaces.

The SVGs here were drawn by a script from the same layout as that scene, not exported from Excalidraw. Their text is drawn as outlines, so they look the same wherever they're shown.
