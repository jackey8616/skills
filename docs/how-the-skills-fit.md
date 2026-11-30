# How the skills fit together

Two diagrams: what each skill is for and where it hands off to the next, then what happens inside one round of `review-loop`.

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

## Editing the diagrams

`skills-flow.excalidraw` holds both diagrams as one scene. Open it at [excalidraw.com](https://excalidraw.com), edit, and export each diagram as an SVG over the file it replaces.

The SVGs here were drawn by a script from the same layout as that scene, not exported from Excalidraw. Their text is drawn as outlines, so they look the same wherever they're shown.
