# How the skills fit together

Four diagrams: what each skill is for and where it hands off to the next, a whole `review-loop` run from start to end, round by round, with what's still an open issue, a `distill-loop` run, from loose input to a document, and the benchmark's two measures, the follow rate and the complete rate.

## The skills

![How the skills fit together](skills-overview.svg)

- The left column is one piece of work, top to bottom. `deepen` is optional and comes first: it rewrites the prompt. `/goal` isn't a skill. It's what keeps the agent from stopping before the loop ends. `review-loop` implements and fixes, and each round a fresh reviewer runs `test-first-code-review`. The work ends on a status line that a script prints.
- `mine-deviation` works with any skill, not only `review-loop`. When an agent notices it didn't follow one, it drafts an issue for that skill's maintainer. An issue filed here can become the next requirement, which is the arrow back to `/goal`.
- `distill-loop` writes a requirement from loose input: half a thought, a pasted note, a link. Over a few rounds of questions, each with a recommended default, it writes one document, an issue or a file, from a template. Before it delivers the document, it hands the draft to `cold-read`, and fixes what comes back, which is the loop between the two. What's done with the document next is yours: it can be the next requirement, which is its arrow to `/goal`.
- `cold-read` hands one document to a fresh reader with none of the conversation, and passes back the reader's list of what it would have to guess. It judges nothing and changes nothing: what to do with each guess is up to the skill that called it, or to you. `distill-loop` is the skill that calls it, but you can run it yourself on any document written for another session to act on.
- `setup-annotation-guard` is run once in a repo and stands apart from the loop.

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

## The benchmark

![The benchmark: follow rate and complete rate](benchmark.svg)

The benchmark measures a model two ways, each with an evaluator of its own. The follow rate is whether a model, with a skill, follows the skill's instructions, judged by the tools a run calls. The complete rate is how good a model is at the task itself, judged by the outcome only, with the skill and without, so the two can be compared. The dashboard is about the complete rate first. [glossary.md](glossary.md) defines each term.

- `bench.py --model <id>` runs both, with `--vendor codex` for a Codex model. Before any billed run, it checks the CLI is at the version `evaluator/eval_runner/pins.py` pins, and the other prerequisites. Then it prints how many runs it will bill and asks.
- **Follow rate.** `follow_rate_evaluator.py` runs each case three times, each run in a fresh fixture from the case's scaffold. The model loads the skill and its hooks, and is sent `prompt.md`, what a user of the skill types. Graders judge each run. Most are deterministic: `regex`, `tool_used`, `tool_order` and `file_exists`. An `llm` grader stays only where its skill's `llm-graders.txt` says why no pattern can do the job, and a judge model votes on it three times.
- **Complete rate.** `complete_rate_evaluator.py` runs each case that has an outcome check ten times each way, in a fresh fixture each time. With the skill, the model loads the skill and its hooks, and is sent `prompt.md`. Without it, the model loads no skill and no hook, and is sent `baseline-prompt.md`: the same task, asked the way a user who never heard of the skill would ask it. The outcome check, the case's `post-check.sh`, runs on a copy of each run's final tree, the same check either way, one run at a time; the comparison is made from the two rates afterwards. It checks what the task asked for, never how the run got there, and reports reached or missed, or unable when the run left no tree to check. No grader runs.
- **Suites.** A suite, `suites/<name>/`, is a set of skills measured together, such as `deepen`, then `distill-loop` with `cold-read`, then the implementation. The complete rate runs a suite's case with every skill of the set loaded, sending `prompt.md`'s turn and then each of the case's `turns/` in order to one session, as a user would type them, and against no skill at all with `baseline-prompt.md`, one turn. The same outcome check judges both. The follow rate runs no suite case, and the dashboard shows suites apart: a set's result stands for no skill in it.
- Each evaluator writes its rates to a `report.json`, the complete rate's with the skill, without, and the gap between them, in a directory under `TMPDIR`. `bench.py` records both in `site/bench.db`, with none of the runs' transcripts, replies or prompts, and the dashboard reads that database.
- Each skill's `tests/evals.test.sh` runs no model, so CI runs it. It checks that each case loads and its fixture is what it says, and that each outcome check fails where the task isn't done and passes on its reference fix. `check-evals.py` refuses a grader that wouldn't give the same verdict every time.

## Editing the diagrams

`skills-flow.excalidraw` holds the four diagrams as one scene. Open it at [excalidraw.com](https://excalidraw.com), edit, and export each diagram as an SVG over the file it replaces.

The SVGs here were drawn by a script from the same layout as that scene, not exported from Excalidraw. Their text is drawn as outlines, so they look the same wherever they're shown.
