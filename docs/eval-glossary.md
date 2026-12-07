# Evaluation glossary

What each evaluation and benchmark term in this repo means today, so that planning evaluation work uses one word per concept. It records the files as they are: nothing here renames anything, and the files keep their wording until a rename is done (see "Suggested renames").

Scope is evaluation only: `evals.py` and `eval_runner/`, `bench/` and `site/` (the dashboard, which `.github/workflows/pages.yml` publishes unchanged), `docs/evaluations.md`, skills-audit, skills-replay with `replays/README.md`, README's "Benchmark" and "Evaluate existing behaviour cases" sections, and CLAUDE.md's paragraphs on evals, `claude plugin eval` runs and periods. Terms of the other skills' own work, such as review-loop's round or verdict, are defined in their own SKILL.md and stay out.

## How to read the table

- **Term** is the word to use in conversation. A term with several senses has one row per sense, told apart by **Qualifier**.
- **Aliases** are the other names the in-scope files give the same concept, a dashboard label among them. `none` when there are none. Names that are only near each other, such as baseline and base, are not aliases: each has its own row, and each row names the other under "Easily confused with".
- **Files** are repo-root-relative paths, with `:<line>` where one line defines or shows the term. README and CLAUDE.md are cited by section heading, which moves less than a line number.
- A dashboard label has no row of its own. It is an alias of the concept it names ("Cost with the skill", "Outcome"), or, when it is a sentence describing the concept, the row says where it is shown ("Runs that reached the task's outcome").

Choices this document made where the issue that asked for it (#132) left them open:

- Identifiers (flags, report keys, columns, file names) are named in a definition, not listed as aliases, except where a prose alias is itself an identifier (`cost_usd`, `old_skill`, `config`). They name the same concept in code, and renaming them is a code change, not a wording change.
- Ordinary words used in passing are not aliases: "project" or "repo" for the directory a run works in, "check" for a test. "project" also means the user's own repository, so it can't be made to mean fixture.
- `unable` and error are two rows: `unable` is `evals.py`'s status for a run or judgment it could not evaluate; error is how bench and the dashboard count such a run. Evidence and trace are two rows: the trace is one part of the evidence.
- base has one row: in evaluation it is always a git commit a change starts from, whether a replayed PR's or a fixture's. Base's other senses belong to review-loop, outside this scope.
- Score's two rows the issue fixes, case score and skill mean score, are joined by run score and suite score: two more senses of the word that `docs/evaluations.md`, `eval_runner/core.py` and `site/index.html` use, each a concept of its own. The case score row cites the dashboard's Score column; the skill mean score row its "Mean score by skill" heading.
- Runs all passed and Runs passed are rows, not aliases: they count different things.
- harness has its own row, marked not to use, and eval runner lists it as an alias marked not to use.
- "judgment" (a grader's evaluation in `evals.py`'s reports) and other one-name terms such as app-server, collector, regrade, indicator, coverage and vote get no row: they have one name and one meaning in these sources.

## Terms

| Term | Qualifier | Aliases | Definition | Files |
| ---- | --------- | ------- | ---------- | ----- |
| backend | | vendor | The agent CLI a run goes through: `claude` (Claude Code) or `codex` (Codex). `evals.py` takes it as `--backend`, `bench/bench.py` as `--vendor`, and the dashboard labels each model with it. Easily confused with eval runner, which drives the backend. | `evals.py:39`; `bench/bench.py:4`; `README.md` "Benchmark"; `site/index.html:17` |
| eval runner | | harness (do not use) | `evals.py` and `eval_runner/`: the repository command that selects cases, installs the skills for a run, runs each run through a backend, collects its evidence and grades it. Easily confused with backend, the CLI it drives. | `evals.py`; `eval_runner/`; `docs/evaluations.md:3` |
| harness | do not use in evaluation | none | Do not use this word when planning evaluation or benchmark work; say **eval runner** instead. Three evaluation lines use it for the eval runner's own state: skill installation and the generated receipt token. Elsewhere in the repo it means Claude Code or Codex, or the agent's runtime, which is why it misleads here. | `eval_runner/codex_app.py:125`; `eval_runner/delivery.py:214`; `docs/evaluations.md:1020` |
| case | | behaviour case, behaviour eval, eval case | One folder under `skills/<name>/tests/evals/<case>/` in the layout `claude plugin eval` reads: `prompt.md`, `case.yaml`, `graders/`, and optionally a scaffold, `post-check.sh` and `baseline-prompt.md`. A skill's "behaviour evals" are its cases. | `skills/skills-audit/references/writing-cases.md` "Format"; `README.md` "Evaluate existing behaviour cases"; `docs/evaluations.md:1` |
| run | | repetition | One execution of a case by an agent on one backend and model, in one arm, graded on its own evidence. | `docs/evaluations.md:87`; `docs/evaluations.md:648`; `bench/bench.py:55` |
| runs per case | | none | How many runs each case gets: `evals.py --runs N`, and `--outcome-runs N` for a case with an outcome check; a period records it in the `runs_per_case` column. A period uses three, and ten for a case with an outcome check. | `README.md` "Benchmark"; `docs/evaluations.md:87`; `bench/bench.py:104` |
| fixture | | none | The project a case's run works in: a few files, and for a skill that reviews changes, git history, built fresh for each run by the case's scaffold. Easily confused with scaffold, the script that builds it. | `skills/skills-audit/references/writing-cases.md` "Fixtures"; `skills/skills-audit/scripts/prepare.py:17` |
| scaffold | | scaffold script | The script a case names in `case.yaml` (`scaffold_script`, usually `place-files.sh`) that builds its fixture; `--scaffold` lets `claude plugin eval` run it. Easily confused with fixture, what it builds. | `skills/skills-audit/references/writing-cases.md` "Format"; `CLAUDE.md` "Layout"; `skills/skills-audit/scripts/prepare.py:17` |
| grader | a case's check | assertion (skills-audit), expectation (skills-audit), statement (skills-audit) | One file under a case's `graders/`: a header `claude plugin eval` runs (`regex`, `tool_used`, `tool_order`, `file_exists`, or `llm`) and a body stating the same fact in a sentence. skills-audit hands the bodies to skill-creator's grader subagent as "assertions" and "expectations". Easily confused with grader subagent, the agent that grades. | `skills/skills-audit/references/writing-cases.md:3`; `skills/skills-audit/references/writing-cases.md:57`; `skills/skills-audit/scripts/prepare.py:109`; `skills/skills-audit/SKILL.md:70` |
| grader subagent | skill-creator's agent | grader (skills-audit, skills-replay), skill-creator's grader | A subagent that follows skill-creator's `agents/grader.md` and grades runs against a list of expectations, writing `grading.json`. skills-audit starts one per case; skills-replay one per run and one for the original PR. Easily confused with grader, a case's check, and with judge. | `skills/skills-audit/SKILL.md:66`; `skills/skills-replay/SKILL.md:99`; `skills/skills-audit/references/writing-cases.md:67` |
| rubric item | | expectation (skills-replay), statement (skills-replay) | One of the 3–6 statements in a skills-replay task's `rubric` that a good change makes true, checkable from the diff and the reply; skills-replay hands the rubric to the grader subagent as its expectations. Easily confused with grader, which skills-audit also calls an expectation. | `skills/skills-replay/references/task-file.md:26`; `skills/skills-replay/references/task-file.md:71`; `skills/skills-replay/SKILL.md:100` |
| judge | | none | The model that decides an `llm` grader: three independent votes, strict majority. Its profile, transport and model are recorded per period. Easily confused with grader subagent, which grades a whole run for skills-audit and skills-replay. | `docs/evaluations.md` "Judge compatibility"; `README.md` "Benchmark" |
| judge profile | | none | The judging protocol `--judge-profile` selects: `native` (the default), `evidence-v1` or `evidence-v2`; the report records it as `judge.profile`. Easily confused with native's qualifier sense and with app-server profile. | `docs/evaluations.md:183`; `docs/evaluations.md:449`; `evals.py:52` |
| judge transport | | none | How the judge is reached: `--judge-transport api`, `claude-cli` or `codex`, recorded as `judge.transport`, which reads `claude plugin eval` for Claude's native judge. | `docs/evaluations.md:183`; `docs/evaluations.md` "The Codex judge" |
| judge model | | none | The model the judge runs on, independent of the execution model: `--judge-model`, `CODEX_JUDGE_MODEL` in `eval_runner/pins.py`; recorded as `judge.model`. | `docs/evaluations.md:183`; `eval_runner/pins.py` |
| app-server profile | Codex execution | none | How `evals.py` runs Codex: through `codex app-server`, recording Skill and Agent calls and the selected Stop hook. It is the only Codex profile left. Easily confused with judge profile. | `docs/evaluations.md:198`; `docs/evaluations.md` "The app-server profile" |
| native | judge profile | native profile | `--judge-profile native`: the judging protocol that reproduces `claude plugin eval`'s own judge, Haiku, three votes and majority. A period requires it, and `--ablation with-without` needs it. Easily confused with native's qualifier sense. | `docs/evaluations.md:150`; `docs/evaluations.md:449`; `README.md` "Benchmark" |
| native | the backend's own | none | A qualifier meaning the backend's own, as against `evals.py`'s: a native run, trace, evaluator, score or judge is the one Claude Code or Codex produces itself ("Claude's native judge" is `claude plugin eval`'s). Easily confused with the judge profile of the same name. | `docs/evaluations.md:3`; `docs/evaluations.md:72`; `docs/evaluations.md:168`; `docs/evaluations.md:178` |
| arm | `evals.py --ablation with-without` | ablation arm | One side of `evals.py --ablation with-without`: **with the skill** (the case as it is) or **without the skill** (no plugin, no skill, no hook, sent the baseline prompt). `report.json` keeps them under `runs` and `runs_without`. Easily confused with skills-replay's and skills-audit's arms. | `docs/evaluations.md` "A baseline: `--ablation with-without`"; `README.md` "Benchmark"; `site/app.js:321` |
| arm | skills-replay | none | One side of a replay: `skills` (every skill the user has installed loaded) or `plain` (no skills at all). Easily confused with `evals.py`'s arm, which loads one skill or none. | `skills/skills-replay/SKILL.md:9`; `skills/skills-replay/SKILL.md:17`; `replays/README.md` |
| arm | skills-audit | config | One of skills-audit's two configs: `with_skill` (the skill as it is now) or `old_skill` (an earlier version, by default the snapshot taken at iteration 1). Easily confused with `evals.py`'s arm; skills-audit's own "no-skill arm" (`skills/skills-audit/SKILL.md:139`) is that one. | `skills/skills-audit/SKILL.md:42`; `skills/skills-audit/scripts/prepare.py:20` |
| baseline | `evals.py`'s arm without the skill | without arm, no-skill arm, baseline arm | The without-the-skill arm of `--ablation with-without`, run only for cases with an outcome check and a baseline prompt; its graders are neither shown nor counted. The dashboard says "No baseline ran for this case in this period". Easily confused with base and with skills-audit's baseline. | `docs/evaluations.md` "A baseline: `--ablation with-without`"; `README.md` "Benchmark"; `site/app.js:337`; `skills/skills-audit/SKILL.md:139` |
| baseline prompt | | none | A case's `baseline-prompt.md`: the same task as `prompt.md`, asked as a user without the skill would ask it, naming no skill, slash command, `$` mention or skill script. The baseline arm is sent it. Easily confused with skills-replay's `plain_prompt`, which plays the same part for its `plain` arm. | `skills/skills-audit/references/writing-cases.md:35`; `docs/evaluations.md:118` |
| baseline | skills-audit's `old_skill` | `old_skill`, skill snapshot | The earlier version of the skill that skills-audit runs beside the current one from iteration 2 on. Easily confused with `evals.py`'s baseline, which loads no skill. | `skills/skills-audit/SKILL.md:42`; `skills/skills-audit/SKILL.md:84`; `skills/skills-audit/scripts/prepare.py:10` |
| baseline | collector's pre-run state | none | The project's content hashes and git identity captured after the scaffold and before the agent starts, against which `evidence-v2`'s collector reports what a run changed. Easily confused with `evals.py`'s baseline arm. | `docs/evaluations.md:598`; `docs/evaluations.md:621`; `eval_runner/native_evidence.py:26` |
| base | | base commit | The git commit a change starts from: a replayed PR's starting commit (`base` in a task file, and `summarize`'s base row, the hidden tests on it), or a fixture's commit on `main` before the change on its branch. Easily confused with baseline. | `skills/skills-replay/SKILL.md:9`; `skills/skills-replay/SKILL.md:26`; `skills/skills-replay/SKILL.md:49`; `skills/skills-audit/references/writing-cases.md` "Fixtures" |
| original PR | | reference | The merged PR a replay grades both arms against: its `head` commit, with its hidden tests, checks and rubric. | `skills/skills-replay/SKILL.md:9`; `skills/skills-replay/references/task-file.md:11`; `skills/skills-replay/SKILL.md:94` |
| run score | | none | One run's score: the share of its case's graders it passed, weighted. Easily confused with case score. | `site/index.html:18`; `docs/evaluations.md:648` |
| case score | | Score (dashboard) | A case's score in a period: the mean of its scored runs' scores, with the skill only. It answers whether the skill was followed; the dashboard's Score column defines it as "Whether the skill was followed: the mean score of its graders, with the skill". Easily confused with outcome. | `bench/bench.py:55`; `site/app.js:715`; `site/index.html:49` |
| skill mean score | | mean score, Mean score by skill (dashboard), Skill mean score (dashboard) | A skill's score in a period: the mean of its cases' scores, with the skill only. | `README.md` "Benchmark"; `site/index.html:25`; `site/app.js:760` |
| suite score | | none | `evals.py`'s `score` in a report's summary: the mean of fully evaluated cases' mean weighted run scores, null when none was. Easily confused with skill mean score, which bench computes from case scores. | `docs/evaluations.md:647`; `eval_runner/core.py:128` |
| outcome | | Outcome (dashboard), Outcome with the skill (dashboard) | For a case with an outcome check, whether a run's final tree passed it (`reached` or `missed`), and per arm the share of scored runs that reached it. It answers whether the result is better with the skill, and never moves a score. Shown as "Runs that reached the task's outcome" (`site/app.js:546`, `site/index.html:42`). Easily confused with case score. | `docs/evaluations.md:118`; `README.md` "Benchmark"; `site/app.js:718`; `site/index.html:42` |
| outcome check | | none | A case's `post-check.sh` with a `baseline-prompt.md` beside it: run on a copy of every run's final tree, in either arm, and handed the run's last message in the file `EVAL_LAST_MESSAGE` names, for a task whose product is a reply, it decides the run's outcome. It must hold for an agent that never heard of the skill. Easily confused with post-check. | `skills/skills-audit/references/writing-cases.md:31`; `docs/evaluations.md:118` |
| post-check | without a baseline prompt | none | A case's `post-check.sh` with no `baseline-prompt.md`: skills-audit's `collect.py` runs it after a run and saves `post-check.md` for its grader subagent; `evals.py` doesn't run it. Easily confused with outcome check, the same file name with a baseline prompt beside it. | `skills/skills-audit/references/writing-cases.md:29`; `docs/evaluations.md:118` |
| `unable` | | unavailable | `evals.py`'s status for a run, judgment or outcome it could not evaluate: missing evidence, a timeout, an unsupported tool, a CLI failure. `docs/evaluations.md` mostly says "unavailable" of judgments and `unable` of runs. Easily confused with error. | `docs/evaluations.md:127`; `docs/evaluations.md:358`; `docs/evaluations.md:431`; `bench/bench.py:54` |
| error | bench and the dashboard | errored | How bench counts a run `evals.py` recorded as `unable`: an errored run is left out of the case's score and of the outcome rate, and makes its period partial. Easily confused with `unable`. | `bench/bench.py:54`; `site/index.html:52`; `README.md` "Benchmark" |
| evidence | | capture | Everything a run left that its graders are judged on: the trace, the files it wrote, its final message, and, under `evidence-v2`, the collector's sources. Easily confused with trace, one part of it. | `docs/evaluations.md` "Evidence-based regrading"; `docs/evaluations.md` "Evidence-v2 and collector artifacts" |
| trace | | none | A run's event stream, one JSON event a line, tool calls and results in order; what a `target: trace` grader reads. Easily confused with evidence, the whole of what a run left, and with `transcript.md`, the trimmed copy skills-audit's `collect.py` and skills-replay write. | `docs/evaluations.md:178`; `skills/skills-audit/references/writing-cases.md` "Graders hold under `claude plugin eval`" |
| tokens and time per run | | Cost, Cost with the skill (dashboard), Cost without (dashboard), cost a run | An arm's input and output tokens and seconds per run, shown beside its outcome (`costText`). Not money. Easily confused with cost in USD. | `site/app.js:306`; `site/app.js:324`; `site/app.js:325`; `README.md` "Benchmark" |
| cost in USD | | `cost_usd` | The period column `cost_usd`, money; left empty for every new period, and kept only by periods recorded before token counts were. Easily confused with tokens and time per run. | `bench/bench.py:106`; `site/index.html:78`; `README.md` "Benchmark" |
| Runs all passed | | none | A case's runs in a period that passed every grader. A case can score 75% with no run passing all. Easily confused with Runs passed. | `site/app.js:717`; `site/index.html:53` |
| Runs passed | | none | One grader's passing runs in a period, in the case detail's grader table. Easily confused with Runs all passed. | `site/app.js:805` |
| period | | benchmark period | One recorded run of every skill's evals on one backend and model, at one commit, with its CLI version and judge, written to `site/bench.db` by `bench/bench.py period` or `ingest`; partial when a run errored or a case is short. | `bench/bench.py:2`; `README.md` "Benchmark"; `docs/evaluations.md` "Benchmark periods"; `CLAUDE.md` "Layout" |

## Suggested renames

Nothing below is done; each entry sizes a later rename. There is one entry per spelling with several senses, proposing a name per sense, and one per alias, headed `<alias> → <proposed name>`: the row's preferred term, or, where a several-senses entry proposes a new name for that sense, that name, so the two entries agree. An alias the proposal keeps says so in its heading. Near names (base and baseline, Cost and `cost_usd`, Runs all passed and Runs passed) get none: their rows say they are easily confused.

Every search ran from the repo root over every tracked file, tests included, leaving out `site/bench.db` and `bench/testdata/`, with `git grep -IliwE '<pattern>' -- . ':!site/bench.db' ':!bench/testdata/'`: whole word, case-insensitive, an `s?` for plurals, and a multi-word term matched as the phrase. The files listed are those whose matches are in the sense being renamed, read match by match; matches in another sense (another skill's, or plain English) are left out and said so.

### vendor → backend

- Senses: the backend; in review-loop "cross-vendor" (out of scope) and setup-annotation-guard's `vendor/` directory (out of scope).
- Proposed: **backend**. `--vendor` and the `vendor` column would change too, a CLI flag and a database column.
- Search: `vendors?`.
- Files: `CLAUDE.md`, `README.md`, `bench.test.sh`, `bench/bench.py`, `docs/evaluations.md`, `eval_runner/delivery_regrade.py`, `eval_runner/pins.py`, `evals.py`, `site/app.js`, `site/app.test.js`, `site/index.html`.

### harness → eval runner

- Senses: the eval runner (evaluation); Claude Code or Codex, or the agent's runtime (other skills, out of scope).
- Proposed: **eval runner** for the evaluation sense; the other skills keep theirs.
- Search: `harness(es)?`. Left out: CLAUDE.md's "both harnesses" and its review-loop and test-first-code-review test lines, test-first-code-review's `HARNESS:` report line in its tests, the other skills' SKILL.md, scripts and tests, skills-replay's eval graders' "a call the harness refused" (the agent's runtime), and Codex captures under `tests/evals/captures/` (recorded skill text).
- Files: `eval_runner/codex_app.py`, `eval_runner/delivery.py`, `docs/evaluations.md`.

### behaviour case, behaviour eval, eval case → case

- Senses: one, the case.
- Proposed: **case**; "evals" for a skill's cases collectively can stay as "its cases".
- Search: `behaviou?r (cases?|evals?)` and `eval cases?`.
- Files: `CLAUDE.md`, `README.md`, `bench/bench.py`, `docs/evaluations.md`, `eval_runner/__init__.py`, `evals.py`, `site/index.html`, `skills/skills-audit/SKILL.md`, `skills/skills-audit/references/writing-cases.md`, `skills/skills-audit/scripts/check-evals.py`, `skills/skills-audit/tests/scripts.test.sh`, and the header comment of each skill's `tests/evals.test.sh` (`cold-read`, `deepen`, `distill-loop`, `mine-deviation`, `review-loop`, `setup-annotation-guard`, `skills-replay`, `test-first-code-review`), plus `skills/setup-annotation-guard/tests/helpers.sh`. README's heading "Evaluate existing behaviour cases" would change, and with it any link to it.

### repetition → run

- Senses: one, a run.
- Proposed: **run**.
- Search: `repetitions?`.
- Files: `bench.test.sh`, `bench/bench.py`, `docs/evaluations.md`, `eval_runner/claude.py`, `eval_runner/codex_app.py`, `eval_runner/core.py`, `eval_runner/delivery.py`, `eval_runner/regrade.py`, `evals.py`, `tests/evals/test_app_trace.py`, `tests/evals/test_delivery.py`, `tests/evals/test_outcome.py`.

### scaffold script → scaffold

- Senses: one.
- Proposed: **scaffold**. The `scaffold_script` key is `claude plugin eval`'s and stays.
- Search: `scaffold scripts?`.
- Files: `skills/skills-audit/references/writing-cases.md`.

### assertion → grader

- Senses: a grader (skills-audit and two evaluation lines); a test's assertion in test-first-code-review's and review-loop's tests (out of scope); plain English at `docs/evaluations.md:778` and `:855`.
- Proposed: **grader**. The `assertions` key of `eval_metadata.json` is skill-creator's format and would stay.
- Search: `assertions?`.
- Files: `skills/skills-audit/SKILL.md`, `skills/skills-audit/references/writing-cases.md`, `skills/skills-audit/scripts/prepare.py`, `skills/skills-audit/tests/scripts.test.sh`, `docs/evaluations.md` (line 345), `eval_runner/app_trace.py`.

### expectation: two senses

- Senses: a grader, as skills-audit hands it to the grader subagent; a rubric item, as skills-replay does.
- Proposed: **grader** in skills-audit; **rubric item** in skills-replay. The `expectations` field of `grading.json` is skill-creator's format and would stay, so `skills/skills-replay/scripts/replay.py` and `skills/skills-replay/tests/scripts.test.sh`, which read that field, would not change.
- Search: `expectations?`.
- Files: grader sense, `skills/skills-audit/SKILL.md`; rubric item sense, `skills/skills-replay/SKILL.md`.

### statement: two senses

- Senses: a grader's text, "one checkable statement per grader file" (skills-audit); a rubric item (skills-replay).
- Proposed: **grader** in skills-audit; **rubric item** in skills-replay.
- Search: `statements?`. Left out: plain English in review-loop's and skills-replay's eval fixtures and tests.
- Files: grader sense, `skills/skills-audit/references/writing-cases.md`, `skills/skills-audit/scripts/check-evals.py`, `skills/skills-audit/tests/scripts.test.sh`; rubric item sense, `skills/skills-replay/references/task-file.md`.

### grader: two senses

- Senses: a case's check; skill-creator's grader subagent.
- Proposed: **grader** for a case's check, unchanged; **grader subagent** for skill-creator's agent.
- Search: `graders?`, over 500 matches, nearly all a case's check. The subagent sense, read from the matches of `grader subagents?`, `You are a grader`, `skill-creator's grader`, `skills-audit's grader`, `grader calls?` and `the graders say`.
- Files (subagent sense): `README.md` (the skills-audit row), `skills/skills-audit/SKILL.md`, `skills/skills-audit/references/writing-cases.md`, `skills/skills-replay/SKILL.md`, `skills/skills-replay/scripts/replay.py` (its `plan` line's "grader calls"), `skills/skills-replay/tests/evals.test.sh`, `skills/skills-replay/tests/evals/counts-before-running/graders/03-states-count.md`. The last three match `plan`'s printed line, so a rename there changes a script's output and the grader that checks it. The prompts "You are a grader" are skill-creator's wording and would stay.

### native: two senses

- Senses: the judge profile; the backend's own.
- Proposed: for the judge profile, the value **`plugin-eval`**, `--judge-profile plugin-eval`, since it reproduces `claude plugin eval`'s judge. This changes a CLI flag value, the `judge.profile` recorded in reports and `site/bench.db`'s `judge_profile` column, and `bench.py ingest`'s check of a report's profile; old reports would need reading under both names. For the qualifier, **the backend's own** in prose ("Claude Code's own trace"), leaving identifiers such as `native_delivery.py` for a separate change.
- Search: `native`. The profile sense by `(['"]native['"]|judge-profile native|native profile|profile native|judge_profile.*native)`.
- Files, profile sense: `CLAUDE.md`, `README.md`, `bench.test.sh`, `bench/bench.py`, `docs/evaluations.md`, `eval_runner/claude.py`, `eval_runner/codex_app.py`, `eval_runner/delivery_regrade.py`, `eval_runner/evidence.py`, `eval_runner/judge.py`, `eval_runner/native_delivery.py`, `eval_runner/native_evidence.py`, `eval_runner/regrade.py`, `eval_runner/structured_judge.py`, `evals.py`, `tests/evals/test_baseline.py`, `tests/evals/test_codex_judge.py`, `tests/evals/test_collector.py`, `tests/evals/test_delivery.py`, `tests/evals/test_delivery_routes.py`, `tests/evals/test_runner.py`.
- Files, qualifier sense: every file `native` matches, as above, plus `eval_runner/app_trace.py`, `eval_runner/files.py`, `eval_runner/outcome.py`, `eval_runner/plugin_hooks.py`, `tests/evals/captures/README.md`, `tests/evals/captures/codex-app-questions.json`, `tests/evals/captures/native-created-files.json`, `tests/evals/native-judge-settings.json`, `tests/evals/test_adapters.py`, `tests/evals/test_app_server.py`, `tests/evals/test_app_trace.py`, `tests/evals/test_evidence.py`, `tests/evals/test_outcome.py`, `tests/evals/test_plugin_hooks.py`, `tests/evals/test_structured_judge.py`. Left out: `skills/skills-replay/tests/evals.test.sh`, whose "native utilities" are the host's own tools. Captures and settings files are recorded output, which a rename would leave as recorded.

### native profile → `plugin-eval` judge profile

- Senses: one.
- Proposed: follows the entry above: **the `plugin-eval` judge profile**.
- Search: `native profile`.
- Files: `CLAUDE.md`, `bench/bench.py`, `docs/evaluations.md`, `eval_runner/judge.py`.

### arm: three senses

- Senses: `evals.py`'s; skills-replay's; skills-audit's.
- Proposed: **ablation arm** for `evals.py`'s; **replay arm** for skills-replay's; **config** for skills-audit's, the word it already uses.
- Search: `arms?`.
- Files, `evals.py`'s: `CLAUDE.md`, `README.md`, `bench.test.sh`, `bench/bench.py`, `docs/evaluations.md`, `eval_runner/claude.py`, `eval_runner/codex_app.py`, `eval_runner/core.py`, `eval_runner/native_delivery.py`, `eval_runner/outcome.py`, `eval_runner/regrade.py`, `evals.py`, `site/app.js`, `site/app.test.js`, `site/index.html`, `skills/review-loop/tests/evals.test.sh`, `skills/test-first-code-review/tests/evals/post-check.py`, `skills/skills-audit/SKILL.md` (line 139), `skills/skills-audit/references/writing-cases.md`, `tests/evals/captures/README.md`, `tests/evals/test_baseline.py`, `tests/evals/test_delivery.py`, `tests/evals/test_delivery_routes.py`, `tests/evals/test_mcp.py`, `tests/evals/test_outcome.py`, `tests/evals/test_runner.py`.
- Files, skills-replay's: `replays/README.md`, `skills/skills-replay/SKILL.md`, `skills/skills-replay/references/task-file.md`, `skills/skills-replay/scripts/replay.py`, `skills/skills-replay/tests/evals.test.sh`, `skills/skills-replay/tests/evals/counts-before-running/case.yaml`, `skills/skills-replay/tests/evals/counts-before-running/graders/03-states-count.md`, `skills/skills-replay/tests/scripts.test.sh`. `replay.py plan` prints "arms", so its output and the grader on it would change.
- Files, skills-audit's: none; it is never spelled "arm" there.

### ablation arm, an alias of `evals.py`'s arm → ablation arm, kept

- Senses: one.
- Proposed: **ablation arm** is itself the proposed name above; until that rename, "arm" with its qualifier.
- Search: `ablation arms?`.
- Files: `CLAUDE.md`, `docs/evaluations.md`, `eval_runner/regrade.py`.

### config, an alias of skills-audit's arm → config, kept

- Senses in evaluation: skills-audit's arm; elsewhere configuration (a CLI's config, a runner's config, `.coveragerc`), out of this sense.
- Proposed: **config**, kept, as the arm rename above proposes it.
- Search: `configs?`, read for skills-audit's `with_skill` and `old_skill`.
- Files: `skills/skills-audit/SKILL.md`, `skills/skills-audit/scripts/prepare.py`, `skills/skills-audit/scripts/collect.py`, `skills/skills-audit/tests/scripts.test.sh`.

### baseline: four senses

- Senses: `evals.py`'s arm without the skill; the baseline prompt; skills-audit's `old_skill`; the collector's pre-run state.
- Proposed: **without-skill arm**; **plain prompt**, the name skills-replay gives the same thing (`plain_prompt`), with `baseline-prompt.md` becoming `plain-prompt.md`, which every case with an outcome check, `evals.py`'s adapters and their tests read; **previous version** for skills-audit's; **pre-run snapshot** for the collector's.
- Search: `baselines?`. Left out: setup-annotation-guard's and review-loop's own baselines, `site/style.css`'s CSS `baseline`, and distill-loop's test text.
- Files, without-skill arm: `CLAUDE.md`, `README.md`, `bench.test.sh`, `bench/bench.py`, `docs/evaluations.md`, `eval_runner/claude.py`, `eval_runner/codex_app.py`, `eval_runner/core.py`, `eval_runner/regrade.py`, `evals.py`, `site/app.js`, `site/app.test.js`, `skills/skills-audit/references/writing-cases.md`, `tests/evals/test_baseline.py`, `tests/evals/test_outcome.py`, `tests/evals/test_mcp.py`.
- Files, baseline prompt (also searched as `baseline[-_ ]prompt`): `CLAUDE.md`, `README.md`, `bench.test.sh`, `bench/bench.py`, `docs/evaluations.md`, `eval_runner/claude.py`, `eval_runner/codex_app.py`, `eval_runner/core.py`, `evals.py`, `skills/skills-audit/references/writing-cases.md`, `skills/review-loop/tests/evals.test.sh`, `skills/test-first-code-review/tests/evals.test.sh`, `tests/evals/test_delivery_routes.py`, `tests/evals/test_outcome.py`, and the fourteen `baseline-prompt.md` files, four under `skills/review-loop/tests/evals/` and ten under `skills/test-first-code-review/tests/evals/`, renamed.
- Files, skills-audit's: `skills/skills-audit/SKILL.md`.
- Files, collector's: `docs/evaluations.md`, `eval_runner/claude.py`, `eval_runner/codex_app.py`, `eval_runner/collector.py`, `eval_runner/native_evidence.py`, `tests/evals/test_collector.py`, `tests/evals/test_delivery.py`, `tests/evals/test_delivery_routes.py`, `tests/evals/captures/codex-app-full-run.json` (recorded).

### without arm, no-skill arm, baseline arm → without-skill arm

- Senses: one, `evals.py`'s arm without the skill.
- Proposed: **without-skill arm**, as above.
- Search: `no-skill arm|without arm|baseline arm`.
- Files: `CLAUDE.md`, `bench.test.sh`, `bench/bench.py`, `eval_runner/claude.py`, `eval_runner/codex_app.py`, `eval_runner/core.py`, `eval_runner/regrade.py`, `evals.py`, `skills/skills-audit/SKILL.md`, `tests/evals/test_baseline.py`, `tests/evals/test_outcome.py`.

### skill snapshot → previous version

- Senses: skills-audit's snapshot of the skill; elsewhere skills-replay's repo snapshots and the eval runner's file snapshots, out of this sense.
- Proposed: **previous version**.
- Search: `snapshot`.
- Files: `skills/skills-audit/SKILL.md`, `skills/skills-audit/scripts/prepare.py`, `skills/skills-audit/tests/scripts.test.sh`. The directory name `skill-snapshot/` would change with it.

### base commit → base

- Senses in evaluation: one, a commit a change starts from; review-loop's base is out of scope.
- Proposed: **base**, the row's term: "the base commit" in prose becomes "the base". The word base itself stays, so the task file's `base` field and `summarize`'s `base` row are unchanged; that base is easily confused with baseline is the rows' to say, not a rename's.
- Search: `base commits?`. Left out: writing-cases.md's "the base committed on `main`", a verb the whole-word search doesn't match.
- Files: `skills/skills-replay/SKILL.md`, `skills/skills-replay/scripts/replay.py`.

### reference → original PR

- Senses in evaluation: skills-replay's original PR; elsewhere a reference fix (`post-check-fix.sh`), a reference runner, and plain English, out of this sense.
- Proposed: **original PR**.
- Search: `reference`.
- Files: `skills/skills-replay/SKILL.md`, `skills/skills-replay/references/task-file.md`, `skills/skills-replay/scripts/replay.py`, `skills/skills-replay/tests/scripts.test.sh`. `replay.py` writes a `reference/` directory, which would change too.

### score: four senses

- Senses: a run's score; a case score; a skill mean score; the suite score.
- Proposed: **run score**, **case score**, **skill mean score**, **suite score**, wherever "score" alone could be read as another of them; the `score` keys and columns would stay.
- Search: `scores?`, read by sense.
- Files, run score: `docs/evaluations.md`, `eval_runner/core.py`, `bench/bench.py`, `site/index.html`.
- Files, case score: `README.md`, `bench/bench.py`, `bench.test.sh`, `site/app.js`, `site/app.test.js`, `site/index.html`.
- Files, skill mean score: `README.md`, `site/app.js`, `site/app.test.js`, `site/index.html`.
- Files, suite score: `docs/evaluations.md`, `eval_runner/core.py`, `evals.py`.

### Score (dashboard) → case score

- Senses: one.
- Proposed: the column label **Case score**.
- Search: `"Score"` in `site/`.
- Files: `site/app.js`.

### mean score → skill mean score

- Senses: one in these sources, a skill's; the dashboard's Models table shows a skill's mean score on shared cases.
- Proposed: **skill mean score**.
- Search: `mean scores?`.
- Files: `README.md`, `site/app.js`, `site/app.test.js`, `site/index.html`.

### Outcome, Outcome with the skill → outcome

- Senses: one, the outcome; "Outcome with the skill" is the with-the-skill arm's.
- Proposed: **outcome**, unchanged, with the arm named after it where it matters.
- Search: `Outcome with the skill` and the label `"Outcome"`.
- Files: `site/app.js`, `site/app.test.js`, `site/index.html`, `README.md`, `docs/evaluations.md`.

### unavailable → `unable`

- Senses in evaluation: a run's or judgment's `unable`; on the dashboard, a figure that can't be shown (`site/`), and cold-read's and distill-loop's `unavailable` status lines, out of this sense.
- Proposed: **unable**.
- Search: `unavailable`.
- Files: `CLAUDE.md`, `docs/evaluations.md`, `eval_runner/app_trace.py`, `eval_runner/claude.py`, `eval_runner/codex_app.py`, `eval_runner/core.py`, `eval_runner/delivery.py`, `eval_runner/delivery_regrade.py`, `eval_runner/evidence.py`, `eval_runner/grading.js`, `eval_runner/judge.py`, `eval_runner/native_delivery.py`, `eval_runner/native_evidence.py`, `eval_runner/outcome.py`, `eval_runner/process.py`, `eval_runner/regrade.py`, `eval_runner/structured_judge.py`, `evals.py`, `tests/evals/captures/README.md`, `tests/evals/test_adapters.py`, `tests/evals/test_codex_judge.py`, `tests/evals/test_delivery_routes.py`, `tests/evals/test_runner.py`, `tests/evals/test_structured_judge.py`.

### errored → error

- Senses: one.
- Proposed: **error**, as bench's `errors` column has it.
- Search: `errored`.
- Files: `README.md`, `bench/bench.py`, `eval_runner/outcome.py`, `site/app.js`, `site/app.test.js`, `site/index.html`.

### capture → evidence

- Senses: a run's evidence as saved; the collector's capture of the project before and after; Codex captures kept as test data (`tests/evals/captures/`). The first is evidence.
- Proposed: **evidence** for a run's saved evidence; the collector's pre-run state takes **pre-run snapshot**, as baseline's entry proposes; `tests/evals/captures/` stays.
- Search: `captures?`.
- Files: `docs/evaluations.md`, `eval_runner/app_trace.py`, `eval_runner/codex_app.py`, `eval_runner/collector.py`, `eval_runner/delivery.py`, `eval_runner/delivery_regrade.py`, `eval_runner/native_evidence.py`, `eval_runner/regrade.py`, `eval_runner/structured_judge.py`, `tests/evals/captures/README.md`, `tests/evals/test_adapters.py`, `tests/evals/test_app_trace.py`, `tests/evals/test_baseline.py`, `tests/evals/test_collector.py`, `tests/evals/test_delivery.py`, `tests/evals/test_delivery_routes.py`, `tests/evals/test_evidence.py`, `tests/evals/test_mcp.py`, `tests/evals/test_plugin_hooks.py`, `tests/evals/test_structured_judge.py`.

### Cost, Cost with the skill, Cost without, cost a run → tokens and time per run

- Senses: the dashboard's tokens and time per run; skills-replay's "mean cost" (`cost_usd` of a replay run), which is money.
- Proposed: the column labels **Tokens and time with the skill** and **Tokens and time without**; "cost a run" → **tokens and time per run**.
- Search: `Cost with(out)?( the skill)?` and `cost a run`.
- Files: `site/app.js`, `site/app.test.js`, `README.md`, `bench.test.sh`, `bench/bench.py`.

### `cost_usd` → cost in USD

- Senses: bench's period column; skills-replay's per-run cost, the same thing in a replay.
- Proposed: **cost in USD** in prose; the `cost_usd` column and field stay, since a database and saved results use them.
- Search: `cost_usd`.
- Files: `README.md`, `bench.test.sh`, `bench/bench.py`, `site/app.js`, `site/app.test.js`, `skills/skills-replay/scripts/replay.py`, `skills/skills-replay/tests/scripts.test.sh`; only `README.md`'s prose would change.

### benchmark period → period

- Senses: one.
- Proposed: **period**.
- Search: `benchmark periods?`.
- Files: `bench/bench.py`, `docs/evaluations.md`, `eval_runner/pins.py`.
