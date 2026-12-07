# How the skills fit together

Four diagrams: what each skill is for and where it hands off to the next, a whole `review-loop` run from start to end, round by round, with what's still an open issue, a `distill-loop` run, from loose input to a document, and how the skills' evals are run and recorded.

## The skills

![How the skills fit together](skills-overview.svg)

- The left column is one piece of work, top to bottom. `deepen` is optional and comes first: it rewrites the prompt. `/goal` isn't a skill. It's what keeps the agent from stopping before the loop ends. `review-loop` implements and fixes, and each round a fresh reviewer runs `test-first-code-review`. The work ends on a status line that a script prints.
- `mine-deviation` works with any skill, not only `review-loop`. When an agent notices it didn't follow one, it drafts an issue for that skill's maintainer. An issue filed here can become the next requirement, which is the arrow back to `/goal`.
- `distill-loop` writes a requirement from loose input: half a thought, a pasted note, a link. Over a few rounds of questions, each with a recommended default, it writes one document, an issue or a file, from a template. Before it delivers the document, it hands the draft to `cold-read`, and fixes what comes back, which is the loop between the two. What's done with the document next is yours: it can be the next requirement, which is its arrow to `/goal`.
- `cold-read` hands one document to a fresh reader with none of the conversation, and passes back the reader's list of what it would have to guess. It judges nothing and changes nothing: what to do with each guess is up to the skill that called it, or to you. `distill-loop` is the skill that calls it, but you can run it yourself on any document written for another session to act on.
- `setup-annotation-guard` is run once in a repo and stands apart from the loop, with the two skills above it.
- `skills-audit` and `skills-replay` work on the skills themselves. One runs a skill's evals and improves it. The other replays merged PRs to measure what the skills add.

Purple is model-invoked: the agent uses the skill when the request fits. Green is user-invoked: you type its name. Grey isn't a skill.

## review-loop from start to end

![review-loop from start to end](review-loop-flow.svg)

- You do the two ends: settle the requirement before the run, and decide whether to commit after it. The middle runs without you.
- `lock.sh` runs once, before round 1. It locks the requirement, the base, the round limit, the allow lines, and the base's `checks.txt` and `protected.txt`, then prints a `LOCK` line that names the run. Everything from "implement or fix" to `verdict.sh` repeats each round.
- Green steps are scripts and call no model. Purple steps are the model's. The scripts hold the decisions: `gate.sh` decides whether a round may go to review, and `verdict.sh` decides how the round ended.
- `gate.sh` runs its steps in the order shown. The project's checks run only once the integrity gate passes, and the gate checks integrity and no-change again on the tree they leave. From round 2, `--notes` carries the implementer's claims to the reviewer.
- A gate failure goes back to fix, with no review, and three in a row stop the run. `CONTINUE` goes back to fix too. The run stops by itself at the round limit, ten unless you set another, or when a round changed nothing.
- The reviewer pipes its reply through `test-first-code-review`'s own `report.sh`, which adds a block of fixed lines, into review-loop's `report.sh`, the only way a round's report gets saved. `verdict.sh` refuses a report `report.sh` didn't write, or one changed since, and takes the verdict from that block.
- Only `PASS` goes on to `verify.sh` and to you. A pass is for the tree that was reviewed: `verify.sh` re-checks it, and an edit afterwards makes it stale. `BLOCKED`, `STOPPED`, `ERROR` and `TAMPERED` hand the loop back to you without a pass. `TAMPERED` means the run's `state.json` can't be trusted, and what to do then is yours.
- ○ marks a part that's an open issue, not built yet. Everything else is on `main`, as of when the diagram was drawn.

The diagram shows who decides, not who enforces. The implementer runs the scripts itself and nothing makes it. "What a pass shows, and what it doesn't" in [`review-loop`'s SKILL.md](../skills/review-loop/SKILL.md) says where that leaves a pass.

## A distill-loop run

![A distill-loop run](distill-loop-run.svg)

- You start it with loose input. Each round digests it, reads the repo where the input is about it, and asks what's yours to decide, each question with a recommended default. It writes all that to `round.md`, outside the repo. `round.sh` checks that file and prints the count: which round of ten, and how many points are open. Then it waits.
- Your answers, or more input, start another round. The skill never decides it has asked enough: you say to write it, or round 10 writes it, unless you asked for more.
- Writing fills the template into a draft outside the repo. `check.sh` checks it against the template, and `cold-read` hands it to a fresh reader and keeps the read beside the draft. Each guess is fixed in the document or goes under "To decide". With no read, a point under "To decide" says so, and the document stays a Draft.
- The status comes from "To decide": `Draft` while a point is open, `Ready to hand over` when none is. The last check ends `HANDOVER ok`.
- You choose where it goes, a file or an issue on the repo's `origin`, and no issue is opened before you say yes. An answer to an open point is settled in the draft, and you're asked again. New input starts the rounds again.
- `deliver.sh` prints the end of the reply: the status line, the cold read whole, the points under "To decide", and where the document is. It refuses a document `check.sh` doesn't pass, a read that isn't `cold-read`'s or was changed since, and a document never read cold marked Ready to hand over.

## Running the evals

![Running the evals](evals-run.svg)

- You start a period with `bench.py period`, on Claude Code or Codex. Before any billed run it checks the CLI is at the version `eval_runner/pins.py` pins, and the other prerequisites. Then it prints how many runs it will bill and asks. README's "Benchmark" section has the commands.
- `evals.py` runs every case: three runs, or ten for a case with an outcome check. Each run gets a fresh fixture from the case's scaffold. You can also run `evals.py` yourself on one case or one skill. Its `report.json` then stays in the `--output` directory, and reaches the database only if you record it with `bench.py ingest`.
- Every case runs with its skill, sent `prompt.md`. With `--ablation with-without`, a case with an outcome check also runs without the skill and its hooks, sent `baseline-prompt.md`: the same task, asked the way a user who never heard of the skill would ask it.
- The graders score the runs with the skill, and answer one question: does the agent follow the skill? Most are deterministic: `regex`, `tool_used`, `tool_order` and `file_exists`. An `llm` grader stays only where its skill's `llm-graders.txt` says why no pattern can do the job. A judge model votes on it three times, and each vendor judges its own runs. The baseline's graders are neither stored nor counted.
- The outcome check is the case's `post-check.sh`, run on a copy of each run's final tree, in both arms. It answers the other question: is the result better with the skill? It's never part of a score.
- `bench.py` records the period in `site/bench.db`: a row per case, arm and grader, and none of the runs' transcripts, replies or prompts. The dashboard reads that database. A run that couldn't be scored counts as an error and marks the period partial.
- `evals.test.sh` runs no model, so CI runs it. It checks that every case loads and its fixture holds what the case says, and `check-evals.py` refuses a grader that wouldn't give the same verdict every time.

## Editing the diagrams

`skills-flow.excalidraw` holds the four diagrams as one scene. Open it at [excalidraw.com](https://excalidraw.com), edit, and export each diagram as an SVG over the file it replaces.

The SVGs here were drawn by a script from the same layout as that scene, not exported from Excalidraw. Their text is drawn as outlines, so they look the same wherever they're shown.
