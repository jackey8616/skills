# Writing cases

How to draft a skill's behaviour evals: what to test, the fixture each case runs in, the assertions that grade it, and the offline check that keeps fixtures honest. If the repo already has a skill with evals (`skills/*/tests/evals/`), read one first and follow its shape.

## Format

Copy the format from the "Test cases" section of skill-creator's `references/schemas.md`, or from a case already here: `prompt.md`, `case.yaml`, `graders/NN-few-words.md`, and, for a case that needs files, a scaffold script named in `case.yaml`. The format is strict, and `claude plugin eval` refuses a case that is off by one key. Cases go in `<skill>/tests/evals/<case>/`, not the `evals/` skill-creator uses: `tests/` is where this repo keeps what a skill needs only while it's being worked on, and the installer leaves it out. Run them with `--eval-dir tests/evals`.

## What to test

List the skill's rules that decide an outcome: a verdict, a stop, a refusal, a file written or left alone. Leave out wording rules nobody could grade. Then one case per rule, set up so that following the rule and breaking it give different results.

- Include a case where the skill should say yes. A skill can pass every failing case by failing everything.
- Keep each case to one rule, so a failing assertion names the rule that broke.
- Aim for five or so to start. Each run of each case is billed.

## Fixtures

A case that works on a project builds it in its scaffold script. Build the smallest realistic one: a few files, the language's standard library, and its own test command (a Makefile `test` target), so the run finds it the way a user's repo would offer it. If the skill reviews changes, give it git history: the base committed on `main`, the change on a branch.

The run reads everything in the fixture, so put nothing in it you don't mean to test:

- Commit messages, names, and comments that tell the truth. A misleading one becomes a finding, and the grading drifts to it.
- No incidental mess: unsorted imports, a missing `.gitignore` for caches, a stray TODO. Runs report what they see.
- Names that don't hint at the case. The run should meet the project as a user's.

## Skills that change a project

When the skill's product is changes to a project (rules written, comments removed, a CI step added), a grader reading the diff can't tell whether the result works. Give the case a `post-check.sh` beside its `case.yaml`, run after the run in a copy of the project. Print one line per check (`ok …` or `FAIL …`) and exit 1 if any failed, since the exit status is what reads as passed or failed: the tests still pass, the new lint passes and fails on a planted violation, what must stay is still there. Make each check able to fail: run the script on the untouched fixture in `evals.test.sh` and confirm that the checks about the skill's work fail there. A check that holds before the skill has run proves nothing about it, unless it's about something that must be left as it was. No grader cites its output: `claude plugin eval` keeps none (see "Graders hold under `claude plugin eval`").

With a `baseline-prompt.md` beside it, `post-check.sh` is also the case's outcome check: `complete_rate_evaluator.py` runs it, the same way, in every run of the case, each with no skill loaded and sent `baseline-prompt.md`, and records whether the run reached the outcome. It feeds the benchmark's complete rate, never a score, so it must hold for an agent that never heard of the skill: check what the user asked for by running the final tree (a hidden test, the suite, files that must stay), never a step the skill takes. Without a `baseline-prompt.md`, the task asked as a user who never heard of the skill would ask it, it is no outcome check, and `complete_rate_evaluator.py` doesn't run it. The agent must not read it. Keep it, its reference fix or reply and any hidden test or checker it calls under `tests/` with names starting `post-check` (`post-check.sh`, `post-check-fix.sh` or `post-check-fix.md`, `../post-check.py`): no scaffold copies them into the project, `install.sh` leaves `tests/` out, and both evaluators, `follow_rate_evaluator.py` and `complete_rate_evaluator.py`, leave every `post-check*` file under `tests/` out of each run. In `evals.test.sh`, run it on the untouched fixture, where it fails, and on a reference fix, where it passes.

When the skill's product is a reply, a review's verdict say, the outcome isn't in the tree: `complete_rate_evaluator.py` also hands the check the run's last message, in the file the environment variable `EVAL_LAST_MESSAGE` names, outside the tree's copy. A run that ended with no last message runs it with no such variable, and a check that reads the message fails then, printing one `FAIL` line saying no message was given: a check that passed with none would read as a reply that passed. Ask both prompts, `prompt.md` and `baseline-prompt.md`, in the same words, for the result on a line of its own, and check only that line and exact strings, never the skill's own wording or a block its scripts print, which only a run with the skill writes: a regex over plain-language verdicts misses hedged wording, more often without the skill. Its reference is a reply, `post-check-fix.md`, not a fix: `evals.test.sh` hands it over as the message, alone and as the skill's scripts print it, and a reply that says the opposite, or names the wrong thing, fails. Name a defect by a string only it has, a test's name or the marker it plants, never one the prompt holds: a review that restates the requirement and fails the change for another reason names that too. A defect that is only an absence, a claim no test covers, has none, and its case keeps no check. test-first-code-review's ten outcome cases and `../post-check.py` are the pattern. Keep a case's outcome check only where its pilot tells the arms apart: a fault case whose trap shows in the diff, an old test quieted or a wrong constant, is caught without the skill too, and measures nothing. Pair the fault cases with as many controls, cases where the right review says the change meets its requirement, so an agent that always finds fault doesn't pass them all.

A control is the contrast: a case whose right outcome both sides should reach, with the skill and without it, so a miss with the skill reads as a false alarm the skill caused. Keep a control's outcome check only where both sides reach 9/10 or more in its pilot. A case the side without the skill can't pass is no control: it is an ordinary case, and counts in the skill's gap. The benchmark keeps controls out of a skill's gap and shows them apart, with how often each side raised a false alarm on them, since a control's right outcome needs no skill and averaging it in would about halve the gap.

Every outcome case states its kind, once, in its `post-check.sh`'s opening comment, the `#` lines at its top: a line that starts `# a control case:` for a control, `# a fault case:` for a case whose right review says the change does not meet its requirement, or `# a task case:` for one whose run must get a task done, each followed by what the check wants. That line is all it takes to mark a case a control: `bench/bench.py` reads it from the skills tree of the commit a benchmark run ran, and `bench/migrate.py` from each recorded run's tree, so a run keeps its controls marked whatever later changes do to its cases. `check-evals.py` refuses an outcome case that states no kind, two, or a line that reads like a statement and isn't one (`# a contrl case:`, `# A control case:`), so a mistyped statement can't put a control back in the gap. It also refuses a skill whose outcome cases are all controls, since a control is kept out of the gap and such a skill leaves it nothing to measure, and `bench/bench.py` refuses to run on a skills tree holding one: pair the controls with a fault or task case. A case that states no kind or a mistyped one is no control there, and is refused on its own.

An outcome check needs `baseline-prompt.md`, the task without the skill: the same task as a user without the skill would ask it, in plain text with no frontmatter. Name no skill, slash command, `$` mention or file of a skill's `scripts/`, and ask for what the skill's prompt implies without saying so (the requirement, what must stay, where to leave the work). The user approves each baseline prompt. Only cases with both run in the complete rate, with no skill, ten runs a case in a benchmark run.

## Skills that call another skill

When the skill hands work to another one, such as a reviewer that runs a second skill, a case without that skill tests the hand-off against a stand-in. `claude plugin eval` loads only the skill under test unless `case.yaml` lists more: `plugins: [../../.., ../../../../<other>]`. List the skill itself too, since a list replaces the default. Run such cases from the skills' parent directory, which the CLI needs to load both. `check-evals.py` checks that each entry is a skill beside this one and that the skill itself is listed. Add a grader that the other skill really ran, not just that its name was passed on: a model given a prompt that starts with `/<other>` doesn't always load it.

## Skills that ask mid-run

A run is a subagent: no one answers its questions. For a skill that stops to ask the user, write two cases. In one, the run stops at the question, and the assertions grade what it asked and what it did before asking. In the other, the prompt carries the answers up front, the way a user who knows the questions would type them, and the run goes to the end. If the skill has no word on answers given up front, that's worth reporting either way.

## Text-only skills

A skill that works on its arguments alone, one that rewrites a prompt or drafts a message, needs no fixture. Leave the scaffold out of `case.yaml`, and the run gets an empty directory.

Much of what such a skill makes is judged by taste: whether a rewrite is deeper, or a draft is better. Assert what can be checked: the shape of the reply, what it must not do (do the task it was asked to rewrite, add deliverables), and what each part is about. Leave the rest to the user, who reads the runs' replies. An assertion that needs taste to grade gives a different verdict per grader.

## Prompts

`prompt.md` holds what the user would type. For a user-invoked skill that's `/<name> <arguments>`. In `allowed_tools`, also allow tools the skill shouldn't use. A read-only skill tested without Edit can't show it leaves Edit alone.

## Assertions

One checkable statement per grader file, about the result, not about where a workflow saves it. Every run reads the skill and saves its reply with tools, so "ran no commands" is false in every run. Say what else it must not do: "did nothing beyond reading the skill and saving its reply". Before keeping one, ask:

- Would a run that did nothing pass it? "The project is unchanged" alone, yes. Pair it with what the run must have done.
- Would a wrong answer that happened to land right pass it? A correct verdict for the wrong reason does. Also assert the reason.
- Can it be checked? A side effect on the project is checked against the tool calls that would make it, not against what the run says. An order of steps ("ran the tests before reading the code") is checked against the order of those calls. Both with a deterministic grader, below.

Tighten an assertion that fails one of these questions before you run the case.

### Graders hold under `claude plugin eval`

A case is graded by `claude plugin eval`, which CLAUDE.md tells people to run by hand, and by `follow_rate_evaluator.py`, which records the benchmark's follow rate with the same semantics. Write every grader so that it gives the same verdict every time, with no judge model.

- **Header and body say the same thing.** The header is what `claude plugin eval` runs; the body is a readable sentence stating that same fact, which a person reads, on the dashboard among other places. Say in the body what the pattern matches, and where, when it isn't plain.
- **Cite no file an eval run doesn't write.** `post-check.md`, `repo-state.md` and `changes.diff` don't exist under `claude plugin eval`, so a grader that reads one fails whatever the run did. `check-evals.py` refuses one. What `post-check.sh` checks stays with it; a grader checks what the run wrote, below.
- **No `llm` grader with `focus: trace`.** The judge, haiku by default, sees a trace windowed to its first and last lines, and most lines are streaming deltas, so the tool calls in between never reach it. Check them with a deterministic type:
  - **A side effect, or its absence:** `tool_used`, with `tool`, `input_match` (a regex over the call's input as compact JSON, `{"command":"…","description":"…"}` for Bash), `min` (default 1) and `max`. The project was left alone → `max: 0` over `Write`, `Edit` and `NotebookEdit`, and over a Bash git command that changes the repo (`commit`, `add`, `stash`, `branch`, `checkout -b`, `worktree`, `push`), wherever it points, since a run's project path is random. Calls of every subagent count too. When the skill has to write somewhere outside the project, a scratchpad, a `mktemp` directory or a draft under `/tmp` say, leave that path out of `input_match`, or match only the project's own directories, and say so in the body: otherwise the grader fails every run that does as the skill says.
  - **An order of steps:** `tool_order`, with `before` and `after` each a tool name or `{tool, input_match}`. It compares the first call that matches each.
  - **What a call printed, or a reply said mid-run:** `regex` with `target: trace`. The trace is one JSON event a line, compact, with tool calls as `"type":"tool_use",…,"name":"Bash","input":{"command":"…"}` and their output as `"type":"tool_result",…,"content":"…"`. It also holds the skill's own text and the prompt, so anchor a pattern inside the JSON string it's about, not on words the skill uses.
  - **The final reply:** `regex` with `target: last_message`, the text of the last assistant message. Give `flags` (`i`, `s`, `m`) in the header, not inline.
  - **A file the run wrote:** `regex` with `target: {source: file, path: <path>}`, or `file_exists`.
- **Reword a judgment into a fact a pattern can find.** "The verdict is right" becomes "the reply names verdict X and file Y". A pattern that a wrong reply could still match needs a second grader for what the wrong one would say, or a tighter pattern.
- **An `llm` grader is the last resort.** Keep one only when no rewording can be matched, list it in the skill's `tests/evals/llm-graders.txt` as `<case>/<grader file>: <why it can't be deterministic>`, and give it `focus: last_message` or a file (`focus: { source: file, path: <path> }`). `check-evals.py` refuses an `llm` grader missing from the list, or one with any other focus: `trace`, `{ source: trace }`, or none, which leaves the CLI to pick.
- **Patterns are JavaScript.** `claude plugin eval` compiles `pattern` and `input_match` with JavaScript's RegExp. `check-evals.py` refuses what only Python's `re` has: `\A`, `\Z`, `\z`, `(?P<…>)`, `(?P=…)` and inline flag groups like `(?s)`.

## Suites: skills used together

A suite is a set of skills measured together, as a user would use them one after another, such as `deepen`, then `distill-loop` with `cold-read`, then the implementation. Its cases go in `suites/<name>/tests/evals/<case>/`, beside `skills/`, never inside one skill: the turns sent, the project built and the outcome checked are the suite's, and the skills are only referred to. A suite isn't installed, and its name is never a skill's.

A suite case measures the complete rate alone, with the whole set loaded against no skill at all; the follow rate runs none of them, so it has no `graders/`. It has the files of a skill's outcome case, and turns:

- `case.yaml`: `schema_version`, `name`, `expected_outcome` and the scaffold, if any, as a skill's case has them, and `plugins:` listing every skill of the set, at least two, each as `../../../../../skills/<name>`. It may also list a test-only plugin in the case's own folder to stand in for the environment: only `.claude-plugin/plugin.json` (no key but `name`, `version` and `description`) and `hooks/`, never a skill, so a suite always measures the real ones.
- `prompt.md`: the settings block and turn 1.
- `turns/02-few-words.md`, `turns/03-few-words.md` and on: each later turn, plain text sent as it is, numbered from 02 with no gap. `turns/` holds nothing else. The turns go in order to one session.
- Every turn that starts with `/` names a skill in `plugins:`, and every user-invoked skill there is invoked as `/<name>` by some turn: a user-invoked skill can't load itself, so a run of `deepen`, then `distill-loop`, then the implementation is three turns.
- `baseline-prompt.md`: the without-skill side's one turn. It gives exactly the information the turns with the skills give, the answers to every question a skill in the set would ask included.
- `post-check.sh`: the outcome check, which states its kind as any outcome case's does.
- `tests/evals.test.sh` in the suite runs `python3 check-evals.py suites/<name>` (`"$TESTS/../../../check-evals.py"`), and `tests/README.md` lists it, as a skill's does.

`timeout_seconds` is the budget of every turn together. Run a suite's cases by hand with `TMPDIR=~/.eval-tmp python3 evaluator/complete_rate_evaluator.py suites/<name>`. `evaluator/tests/fixtures/` holds a made-up suite for the evaluator's tests: it's no example to copy.

## `tests/evals.test.sh`

It runs no model, so it runs everywhere, CI included. Two parts:

1. **Format**: every case folder loads. The repo's `check-evals.py <skill-dir>` checks it and prints `ok|<check>` or `bad|<check>|<why>` per line; `check-evals.test.sh` tests it. Read those lines into the test's own pass and fail counts, as `skills/deepen/tests/evals.test.sh` does. Call it as `"$TESTS/../../../check-evals.py"`.
2. **Premises**: build each case's fixture as a run would, and check that what the case claims about it is true. Which tests pass and which fail, on the base and on the change, what files appear, what a dependency import does. One check per claim, with a `case` branch per case name and a failure for a case with no branch. A case with no fixture still has a premise: its prompt is the one the case is about, for example no arguments in the case about none.

Then prove it can fail. In a copy, break one premise per case (make the new test exercise the fix, add an unknown setting, give the base the feature), and check that exactly that check fails. List the test in the skill's `tests/README.md` beside the others, which the repo's lint checks.
