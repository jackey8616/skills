# Evaluate the same behaviour cases in Claude Code and Codex

Two evaluators at the repository root run the existing behaviour cases, on
Claude Code or Codex. Neither is a skill or a native Codex eval command:

- `follow_rate_evaluator.py`, the follow rate: how well a model follows a
  skill's instructions. Each case runs with its skill and hooks loaded, is sent
  its `prompt.md`, and is graded by its graders. It runs no outcome check.
- `complete_rate_evaluator.py`, the complete rate: how often a model reaches a
  task's outcome, with the skill and without it. Each case with an outcome
  check runs on two sides, the same number of runs each: without the skill,
  with no skill, hook or plugin loaded and nothing installed on the machine
  within reach, sent its `baseline-prompt.md`; and with the skill, its skill,
  the skills its `plugins:` list and their hooks loaded and nothing else,
  sent its `prompt.md`. Both are judged by the same outcome check alone, and
  the gap between them is what the skill adds. It runs no grader.

Both read the existing `skills/*/tests/evals/*/case.yaml`, prompt, scaffold,
grader and outcome check files. They maintain no second suite. Execution
artifacts must go in a new directory outside the repository.
`bench/bench.py` runs both, the complete rate first, and records a benchmark
run (see "Benchmark runs" below).

## Setup and offline verification

Use Python 3.10+, Node.js (JavaScript RegExp semantics), git and bash. Install
PyYAML from the repository's existing hash-pinned requirements, preferably in
a virtual environment:

```bash
python3 -m venv /tmp/skills-eval-venv
. /tmp/skills-eval-venv/bin/activate
pip install --require-hashes -r skills/skills-audit/requirements.txt
bash evals.test.sh
python3 lint-skills.py
```

CI's existing `*.test.sh` discovery includes the offline tests. It invokes
no model, Claude or Codex runner. Existing skill fixture checks remain separate
and unchanged. Some existing fixtures assume GNU `sed`/`paste`: on the
development macOS machine, distill-loop's heading check and two skills-replay
scaffolds fail identically on the untouched base. Run those checks in the
repository's Linux CI environment or with GNU tools on PATH. No billed run was added to CI.

The measured runtime versions are Claude Code 2.1.314 and Codex CLI 0.166.0,
and the `claude-cli` judge's is Claude Code 2.1.314; all three are pinned in
`eval_runner/pins.py`, which both evaluators, the judge and `bench/bench.py`
read. So is the `codex` judge's model and reasoning effort; it runs on the
pinned Codex CLI.
Other versions are refused until their evidence format and judge
configuration have been checked; version changes must not silently change
what a comparison measures. `bench.py` checks the pins before it asks to
start, and refuses a benchmark run on any other version before any billed
run, rather than recording one of unable runs. Moving to a new version means
measuring it here first, then changing the pin.

Inventory the cases without executing models:

```bash
python3 follow_rate_evaluator.py --vendor codex --catalog
python3 complete_rate_evaluator.py --catalog
```

A catalog writes nothing and needs no `TMPDIR`: it prints each case and, as
its last line, its report as JSON.

The follow rate's catalog lists every case in the checkout, the complete
rate's only those with an outcome check, each on both its sides; each line
is a case, or a case's side, and its runs. The
offline tests check that every case and grader file in the checkout is listed.
A catalog runs no model and exits 0. Otherwise the follow rate exits 2 when a
judgment was unavailable, 1 when a case failed with complete coverage, and 0
when every case passed; the complete rate exits 2 when a run on either side
was unable, 1 when a run on either side missed the outcome, and 0 when every
run on both sides reached it. Either exits
130 when interrupted, and 2 when the cases changed while it ran.

## Run on a machine with credentials

These commands invoke paid models. Authenticate the execution CLIs there.
The judge of the follow rate's LLM graders follows the vendor, so each vendor
judges itself: `claude plugin eval`'s own judge for Claude Code, and Codex on
the judge model `eval_runner/pins.py` pins for Codex (see "The Codex judge"
below), through the same `codex` sign-in. No option changes it.

Every run writes under `$TMPDIR`, which must be set, to a directory outside
the repository and, for Claude Code's sandbox on Linux, outside `/tmp` and
`/var/tmp` (CLAUDE.md); either evaluator refuses to start without it.
`--output` names the new directory to write into, as a relative path under
`$TMPDIR`, nested ones included, `output/<UTC timestamp>` when it's left
out, as `output/20261207T231356Z`. An absolute path, one that climbs out of
`$TMPDIR` with `..`, a directory that exists (two runs started in the same
second with no `--output` among them) and a `TMPDIR` inside the repository
are refused before anything is written. Keeping every run's output under
`$TMPDIR` is what lets a Codex run without the skill be denied all of it
("The complete rate"). The evaluator prints the report's path when it ends.

Start with the same small case in both environments:

```bash
export TMPDIR=~/.eval-tmp
python3 follow_rate_evaluator.py skills/deepen/tests/evals/empty-arguments-asks \
  --vendor claude --runs 1 --output skill-eval-claude-example
python3 follow_rate_evaluator.py skills/deepen/tests/evals/empty-arguments-asks \
  --vendor codex --runs 1 --output skill-eval-codex-example
python3 complete_rate_evaluator.py skills/review-loop/tests/evals/red-check-gets-fixed \
  --vendor claude --runs 1 --output skill-eval-complete-example
```

Select an eval directory, an individual case, a skill directory, or all skills.
`--runs N` (1 to 50) applies the same repetition count to every selected case;
the follow rate's default is 3 and the complete rate's 10, on each side of a
case, so 20 a case. `--model MODEL`
selects only the execution model. It never changes the judge.
For example, a complete selection is:

```bash
python3 follow_rate_evaluator.py skills --vendor claude --output skill-eval-claude-all
python3 complete_rate_evaluator.py skills --vendor codex --output skill-eval-codex-complete
```

`--concurrency N` (`-j N`, 1 to 8, default 1) executes up to N cases at once,
in either evaluator, for either vendor; in the complete rate, each side of a
case counts as one, and runs, is interrupted, kept or left pending on its
own, in its own `case-<n>-without/` or `case-<n>-with/`. Each case still has its own
`case-<n>/` directory, its own processes and, for Codex, its own private
`CODEX_HOME` holding a copy of `auth.json`, so cases share no state;
`report.json` keeps the selection's order and is rewritten as each case
finishes, and the console lines come in finishing order. Running more at once
can meet the execution model's or the judge's rate limits. Codex retries a 429
itself, and the run records each retry, but a case that waits out its whole
time limit is unable; eight Codex cases at once did that once, so keep a Codex
run to `--concurrency 4` or lower. Ctrl-C stops every running child process:
each case caught running is recorded `Interrupted by operator`, and the cases
not started stay `Execution pending`, as in a sequential run. `--catalog` runs
no agent and ignores the option:

```bash
python3 follow_rate_evaluator.py skills --vendor codex --concurrency 4 --output skill-eval-codex-all
```

### The complete rate

A case may carry an outcome check, `post-check.sh` beside its `case.yaml`,
and a baseline prompt, `baseline-prompt.md`: the same task as `prompt.md`,
asked as a user without the skill would ask it, naming no skill, slash
command, `$` mention or skill script. It takes both: a `post-check.sh` with
no baseline prompt is `claude plugin eval`'s own check after a run, which
`collect.py` reads, not an outcome check, and the complete rate leaves such a
case out. `complete_rate_evaluator.py` runs each case it selects on its two
sides, as many runs each, `--runs`, 10 by default, each case's side without
the skill then its side with it, in selection order:

- **Without the skill:** sent `baseline-prompt.md`, with no skill, hook or
  plugin loaded.
- **With the skill:** sent `prompt.md`'s body, its frontmatter left out, as a
  user of the skill types it and as the follow rate sends it: as is on Claude
  Code, and on Codex with the leading `/` turned into `$` when the prompt is
  `/<the case's skill>` or starts with `/<the case's skill> `. Loaded: the
  case's skill, the skills its `plugins:` list, and their hooks, each skill
  copied as `install.sh` installs it, its own `tests/` left out, so no
  `post-check*` file, eval or fixture is within reach.

Both sides have every other setting in common and differ only by those. On
each, every run is in a fresh fixture from the case's scaffold, and the
outcome check runs on a throwaway copy of the tree the run left. It records the run as `reached` when
the check exits 0, `missed` when it exits otherwise, with its `ok` and `FAIL`
counts and a log, `outcome.txt`, in the run's directory, and `unable` when the
run left no tree to check, never started or never ended, or the check itself
ran past its 600 seconds, its log kept all the same. A task whose product is a reply,
a review say, isn't in the tree: the check is also handed the run's last
message, the root agent's final reply as each vendor's evidence carries it
(the last root `result` event of Claude's trace, the root thread's last final
answer in Codex's), in a file beside the copy, never in it, whose path is in
`EVAL_LAST_MESSAGE`. A run that ended with no last message runs the check with
no `EVAL_LAST_MESSAGE`: a check that reads the message fails, and the run
`missed`. No grader runs, and no judge, on either side. `report.json` holds
each case's two sides under `without` and `with`, each with its runs, and its
`summary` is `{"without": {...}, "with": {...}}`, each side's cases, runs,
runs reached and errors, and the rate over the runs checked; an unable run is
an error and left out. `runs_per_case` is the runs of each side. The gap is
recorded beside them: each case's `gap`, the rate with the skill minus the
rate without it, each over its own runs that didn't error, and the report's
`gap` over every case, the mean of the cases' gaps, each case weighted alike,
over the shared cases, those with a run that didn't error on both sides. Each
is `{"value", "cases", "shared", "errors"}`: `value` null when no case is
shared, `cases` the cases it is over, `shared` the shared ones, and `errors`
whether any side had a run that errored. It isn't the summary's two pooled
rates subtracted: they can be over different cases, so that difference can
turn the gap's sign. Each side's pooled rate and its runs scored stay in the
summary. The comparison is the report's: the outcome
check judges one run at a time and isn't told which side it ran on.

Neither the agent nor the scaffold can read the check, in either evaluator:
each scaffold runs from a copy of the case with every `post-check*` file left
out, Codex installs no skill's `tests/`, and the copy of `skills/` the follow
rate hands `claude plugin eval` leaves out every file under a `tests/` whose
name starts with `post-check`.

Claude Code runs directly, as `claude -p`, never through `claude plugin eval`,
which would grade the case's graders, on both sides, so they share one runner
and the same sandbox settings. Each run has:

- a private `HOME` and `CLAUDE_CONFIG_DIR`, empty but for a copy of the
  signed-in credentials, deleted after the run, so nothing installed on the
  machine (`~/.claude/skills`, `~/.claude/plugins`, `~/.claude/settings.json`,
  `~/.agents/skills` and the like) is within reach; with the skill, it also
  holds the case's skills, each at `~/.claude/skills/<name>`;
- without the skill, `--setting-sources ""`, so no user, project or local
  settings, and `--disable-slash-commands`, so no skill, not even one the
  fixture holds; with the skill, `--setting-sources user`, the private
  home's alone, since Claude Code loads `~/.claude/skills` only with user
  settings, and no `--disable-slash-commands`, so `prompt.md`'s slash command
  reaches the skill, while in the same `--settings` `disableBundledSkills`
  turns off the skills Claude Code builds in and `skillOverrides` the two it
  leaves on (`design`, `doctor`);
- none of the variables through which a hosted Claude Code session syncs its
  own skills and plugins into a child (`CLAUDE_CODE_SYNC_SKILLS`,
  `CLAUDE_CODE_SYNC_PLUGINS`, `CLAUDE_CODE_HOST_SKILL_CATALOG`,
  `CLAUDE_CODE_SYNC_SESSION_REFS`), so a run started from a cloud session has
  none of that session's skills;
- `--strict-mcp-config` with no MCP server;
- Claude Code's own sandbox turned on through `--settings`
  (`sandbox.enabled`, Bash allowed inside it, no unsandboxed command);
- `--tools` naming the only tools within reach, the ones the same case's
  follow rate runs are given: the case's own `allowed_tools`, and Bash,
  Write, Edit and Agent on top of them, and with the skill Skill too, so a
  skill can load the skill its `plugins:` lists by name, as review-loop's
  cases hand work to test-first-code-review; each allowed with
  `--allowedTools` too, which alone would only spare them a prompt and leave
  every other tool there;
- every plugin Claude Code builds in (`cc-plugin-agents-md`,
  `cc-plugin-telemetry`, `cc-plugin-privacy`, `cc-plugin-plugin-authoring`)
  turned off through `enabledPlugins` in the same `--settings`, since an
  empty home and no setting sources still load them;
- with the skill, the hooks of the case's plugins, in the same `--settings`,
  each command run with `CLAUDE_PLUGIN_ROOT` naming a copy of its plugin
  beside the run, as Claude Code runs a plugin's hook (any `--setting-sources`
  leaves the settings passed on the command line in force); none of the
  selected cases lists one today;
- the case's `max_turns`, and its `timeout_seconds`, 600 where it names none.

The run's own `init` event is checked too: a run whose `init` lists a plugin,
a skill, an MCP server or a tool beyond those (Agent may show as `Task`)
is unable, a skill Claude Code builds in included, and says what it had, so
a flag a later Claude Code ignores never lets a run with more within reach
count as reached or missed. With the skill, the case's own skills are the
only skills it may list.

Its stream-json trace is kept, and its last message and token counts are read
from it. On Linux the sandbox needs `bubblewrap` and `socat`, and writes under
`/tmp` and `/var/tmp` are denied, so set `TMPDIR` as CLAUDE.md says.

Codex runs through its app-server, as the follow rate does, on both sides
with a private `HOME` beside its private `CODEX_HOME`, so no
`~/.agents/skills` and no user config, and connectors off (see "The
app-server transport" below). Without the skill, it has no skill installed,
no hook, no Skill tool, the Agent tool only where the case allows it, and
developer instructions that describe that Agent tool alone and name no skill
(none at all for a run with no Agent tool). With the skill, it has what the
follow rate's runs have, the case's skills, their hooks, the Skill tool and
the follow rate's developer instructions, and runs no grader or judge but
the outcome check.

A private `HOME` and `CODEX_HOME` keep Codex from loading the machine's
skills, not from reading them: `workspace-write` limits writes, not reads.
So a Codex run without the skill (issue #127) starts its root thread, and
every thread it starts through Agent, with no `sandbox`, which would drop a
profile, and a permission profile in `thread/start`'s `config`,
`eval-without-skill`, which extends Codex's `:workspace` and denies every
place a copy of a skill is known to lie to each tool call and every command
it starts (`codex_app.denied`):

1. every run's copies and logs: all of `$TMPDIR` and `/tmp`, where every
   evaluator's output now lies, and this run's own evaluator output, so the
   skill copies, hook plugins, rollouts, transports, traces, private homes
   and scaffold copies (`run-<k>/case/`) of every run with a skill, of
   either rate or vendor, this run's own `case/` among them, another run's
   live `skills-app-auth-*` `CODEX_HOME`, and review-loop's run directories,
   under `$TMPDIR/review-loop`, `/tmp/review-loop` and `$REVIEW_LOOP_HOME`;
2. the evaluator's user's installed skills: `~/.agents/skills`, the
   `skills/` of `$CODEX_HOME` (else `~/.codex`), `~/.claude/skills` and
   `$CLAUDE_CONFIG_DIR/skills`;
3. each of the case's skills and plugins in the checkout, whole, `tests/`
   included; the repo's other skills stay readable, unless the checkout
   itself lies under `$TMPDIR` or `/tmp`, which are denied whole.

Only places that exist are listed, and none another already holds: the
sandbox mounts each deny, and fails a thread whose deny is missing under
a directory it already denies. `$REVIEW_LOOP_HOME`, when set, is made
first if it isn't there, since a run with the skill, or the user's own
review-loop session, can make a run directory in it while this run goes on. The run's project, its working directory,
stays readable and writable, `git` included, and the run gets a temp
directory of its own, `run-<k>/tmp/`, as its `TMPDIR`, and its private
`HOME`, both granted `write` under the denies: a command writing to `/tmp`
by name rather than to `$TMPDIR` fails on this side. Codex itself has to
be installed outside `$TMPDIR` and `/tmp`, since its sandbox helper runs its
own binary; a run whose `codex` lies there is unable and says so. Before the
prompt goes, the run asks `skills/list` for its working directory, which
its Agent threads share, and a skill of the case it returns, by name or by
the directory it sits in, leaves the run unable, with the skills in its
reason; Codex's own system skills under `CODEX_HOME/skills/.system/` are
returned and allowed. The answer is kept as `skills-list.json`. The side
with the skill is denied nothing.

`tests/evals/test_without_skill.py` checks each of the four places on a
made-up case that allows Agent: that the root thread's and an Agent
thread's `thread/start` parameters deny each location and carry no
`sandbox`, and that a case skill `skills/list` returns leaves the run
unable. Against `48918e7`'s `eval_runner/` each of the four fails, naming
the readable path. On 2026-12-07, the parameters the fixed setup sends for
`skipping-a-test-never-passes` were given to the real `codex-cli 0.166.0`
app-server, with no model: `thread/start` answered
`"activePermissionProfile": {"id": "eval-without-skill", "extends":
":workspace"}`; `skills/list`, with the private `HOME`, returned only the
five system skills (`imagegen`, `openai-docs`, `review-agent`,
`skill-creator`, `skill-installer`); and `command/exec` with no
`sandboxPolicy`, on an app-server configured with the same profile (it runs
under the server's profile, not a thread's), failed to read a skill copy of
a run with the skill and a review-loop run directory under `$TMPDIR` (`No
such file or directory`), `~/.agents/skills/review-loop/SKILL.md` and the
checkout's `skills/review-loop/SKILL.md` (`Permission denied`), while it
wrote in the project and made a temp file in `run-<k>/tmp/`. A model's own
tool calls under the profile need a billed run and weren't tried.

Each run of either evaluator records `duration_seconds` and `usage`, its
token counts: `input_tokens`, every input token, cache reads and writes
included, `cached_input_tokens`, the cache reads among them, and
`output_tokens`, reasoning included. Claude's come from the trace's result
event, `modelUsage` summed over every model the session called, subagents
included; Codex's from every `rawResponse/completed` on every thread. `usage`
is null when the record holds none. The report's top level records the
`evaluator`, the `vendor` and its version, the requested `model`,
`started_at`, the run's wall-clock `duration_seconds`, and, for the follow
rate, `judge`: its `transport` (`claude plugin eval` for Claude's own judge,
`codex` for Codex's) and `model`.

### Benchmark runs

`bench/bench.py --model <id>` runs `complete_rate_evaluator.py`, then
`follow_rate_evaluator.py`, each once over every case, for either vendor,
`--vendor claude` (the default) or `--vendor codex`, with each evaluator's
default runs, 20 for a case with an outcome check, 10 each side, and records
both reports in `site/bench.db` as one benchmark run, with its vendor, CLI
version, judge, token counts and duration, both sides' runs among them.
`complete_results` holds a row per side of each case, its `arm` `without` or
`with`; `benchmark_runs.complete_runs_per_case` is the runs of each side. A
case's side that ran short, never started or had an error makes the
benchmark run partial; a complete rate report whose summary lacks a side, or
whose runs per case differ from what was asked, is refused, nothing
recorded. The benchmark runs recorded before the sides ran each case without
the skill alone: their rows are `arm = 'without'`, and the dashboard shows
their with-skill side and gap as not measured.
Each evaluator writes into `$TMPDIR/bench-<id>/complete-rate` or
`$TMPDIR/bench-<id>/follow-rate`: `bench.py` passes them as `--output
bench-<id>/complete-rate` and `bench-<id>/follow-rate`, names under
`TMPDIR`, not paths.
`--only complete-rate` or `--only follow-rate` runs one and records nothing.
README's "Benchmark" section has the commands and prerequisites.

### The app-server profile

The app-server profile records Skill calls, fresh-thread Agent delegation and
the selected Stop hook. It is the Codex profile that evaluates every grader
type and tool the cases use (`test_codex_app_server_evaluates_every_current_grader`
checks the checkout, and `--catalog` names any grader it can't):

- `tool_used` on Bash, Skill, Agent, Write, Edit, NotebookEdit, Read, Glob and
  Grep. The app-server projection is closed: an unknown tool, item or response
  leaves the evidence incomplete, and every count is then unable. Complete
  evidence holds every call the run made, so a count is what was observed.
  A complete native MCP pair is known to be a distinct server/tool invocation,
  so it does not invalidate these supported-tool counts, including zero counts.
  MCP calls never become Bash, Skill, Agent or another supported tool.
  apply_patch's add is a Write with the file's whole content, its update or
  delete an Edit with the diff, each with the absolute `file_path`. Codex has
  no Read, Glob, Grep or NotebookEdit tool, so their count is zero; it reads
  through the shell, which the Bash graders see.
- `file_exists`, as Claude Code's evaluator implements it: the path as an
  anchored glob (`**/` any directories or none, `**` any text, `*` within one
  path segment, `?` one character) against each path in the run's new-file
  list, the same list as the `files` target; `exists` defaults to true.

A judgment can still be unable on a run whose evidence turns out incomplete;
that is the run's evidence, not the grader. The first full app-server run, on
2026-12-05 at `--concurrency 8`, showed four shapes of complete evidence the
projection then refused, and it now reads them:

- An `error` notification with `willRetry: true`, such as a 429 that drops the
  response stream, is recorded under the evidence's `retries`, and the turn
  Codex completes after the retry is the evidence. A failed attempt's items
  reach no response boundary, so they still leave the evidence incomplete. An
  error Codex won't retry still ends the run.
- A `configuration_update` response item, the turn's reasoning effort changing,
  is a setting: no call and no text.
- A `request_user_input_async` call Codex refused before delivery, whose output
  begins `failed to parse function arguments`, showed the user nothing, and
  projects to no message; the model's next call is the question.
- A delivered question the model gave no options carries `"options": null`;
  it is the same question.

The model's own multi-agent tools are a limit, not a gap: gpt-6.2-sol's
metadata sets `multi_agent_version` v2, which offers the `collaboration`
namespace (`spawn_agent` and the rest) whatever `features.multi_agent` or
`features.multi_agent_v2` say, and `spawn_agent` sends the child its task
encrypted. No Agent call can be written for it, so a run that uses one is
unable, with that reason; the developer instructions tell the model to delegate
only through the supplied Agent tool. Eight cases at once also met the OpenAI
rate limit: one case spent its 600 seconds reconnecting and was unable on its
deadline, so `--concurrency 4` or lower suits a Codex run.

skills-replay's two scaffolds stopped at `Scaffold failed`: they use GNU
`sed -i`, which macOS's BSD sed refuses. Put Homebrew `gnu-sed` first on PATH,
as the macOS note below says, before a run on a Mac. The 55/55 coverage below
was measured on the older revision's graders.

Codex runs only through the app-server. The earlier `codex exec` profile, which
recorded only shell calls and so could evaluate 249 of the 445 graders the cases then had, is gone,
with its `--codex-runtime` and `--codex-agent-experiment` options.

### The app-server transport

Codex runs through `eval_runner/app_server.py`, the app-server transport. This
transport records raw stdout, the bidirectional JSON-RPC stream, process errors,
and shutdown state. Its reader runs independently of dynamic tool handlers, so
an Agent handler can start a fresh Codex thread and wait while that child calls
tools. Requests and turn completions are matched by their actual IDs; protocol,
handler, timeout, and execution errors never become successful empty results.
Unexpected approval requests fail the transport instead of being approved.
Handlers must cooperate with the shared deadline and clean up their resources;
shutdown records any handler still running, which must invalidate evaluation.

One case:

```bash
python3 follow_rate_evaluator.py skills/cold-read/tests/evals/finds-planted-gaps \
  --vendor codex --model gpt-6.2-sol --output skill-eval-app-server
```

The adapter provides real dynamic `Skill` and synchronous `Agent` tools. Skill
loads only a selected project's instructions; Agent starts a fresh Codex thread
with the supplied prompt and returns that child's actual final answer. The
selected stand-in reviewer plugin is resolved to its own skill. Parent and child
use the same model and workspace; the child receives a worker-role instruction
so it does the delegated task. Its automatic selected-skill catalog is disabled
to avoid restarting the delegating workflow merely by matching its description;
explicit Skill calls still load selected instructions, including the reviewer.
Delegation is limited to depth 4 and 32 threads; exceeding either invalidates the
run. The original `max_turns` applies to captured root model responses. Child
responses have separate counters: an offline native Claude 2.1.314 probe with
a parent limit of 2 completed successfully with 2 parent and 4 child responses.
`root_model_turns` records the checked count; `model_turns` retains the total,
and evidence includes `model_calls_by_thread`. This corrects the earlier
conservative total-count check without increasing any case's limit. Every
completed thread must have recorded response boundaries. The limit is checked
after capture; the wall-clock timeout remains the live execution bound.
Account-provided connector tools are disabled with the pinned Codex 0.166.0
`features.apps=false` setting, both on the app-server command line and in every
root and delegated thread's configuration. The complete rate's runs use this
policy too; removing skills and hooks there does not enable connectors. The
Codex judge uses the same setting. Shell/file operations and the supplied Skill/Agent
tools remain available according to this adapter's profile; `allowed_tools` is
not claimed to govern connectors. Private `CODEX_HOME`, disabled personal skills,
and approval `never` alone do not prevent connector exposure. Offline transport
substitutes advertise account tools and test that neither root nor child exposes
or dispatches them. The installed pinned CLI's offline feature
listing confirms the setting is recognized; these tests are not a live-account
exposure measurement. Approval policy remains `never`.

Private authentication copies are deleted after execution; transport, rollout
and file evidence remain in the output.

`app_trace.py` checks raw stdout against the incoming wire stream, request and
completion pairs, model response groups, Agent prompts and child final answers.
It projects observed shell operations to Bash, retaining a non-project working
directory as `input.cwd` beside the unchanged command, dynamic calls to Skill/Agent, and
native additions to Write with their exact content, and updates/deletions to
Edit with their actual paths and diffs. Raw code and
wait calls remain under Codex names, including rejected attempts with no native
operation. Shell calls are never invented from JavaScript. Each projected row
retains its wire position and actual parent delegation identity. Unsupported
native operations, unknown plugins and incomplete evidence remain unable.

Native `mcpToolCall` start/completion pairs retain server and tool separately,
arguments, status, structured result and error, thread/turn and operation IDs,
enclosing model call and response group, parent Agent attribution, and original
wire positions in `mcp_calls`. Their trace names are `Codex:MCP:` plus a JSON
server/tool pair, not a Claude tool alias. Approval denial with null result and
API failure in result content with null error remain failed operations; neither
proves a successful external action or by itself a broken transport. Valid pairs
preserve surrounding supported calls. Duplicated, missing, mismatched or
ambiguously owned operations invalidate complete counts and trace assertions.
Arbitrary trace regexes remain unavailable even for complete MCP records: their
Claude-equivalent representation has not been established. A filtered trace is
never passed to a regex as if complete.

Root final answers have an independent validation pass over the original wire:
thread/turn RPCs, final-message ownership and order, response boundary, completion,
and selected Stop hooks. It can retain an answer despite unsupported or broken
operation evidence, but never substitute a child answer or an async question.
Missing/contradictory root lifecycle evidence leaves the final target unavailable
with its own diagnostic. File targets and captured created-file inventories do
not depend on MCP translation. Evaluated pass/fail judgments remain in the report
alongside unavailable judgments; a required unavailable judgment still makes the
run `unable` with null score. See `tests/evals/captures/README.md` for measured
records, synthetic MCP fixtures and unmeasured shapes.

The selected test-only Stop-hook plugin is supported without changing its files.
The adapter copies its command assets outside the fixture, verifies their bytes
against the selected plugin, and installs the original command in the private
Codex home's `hooks.json`. A command-scoped `CLAUDE_PLUGIN_ROOT` points at that
copy. The root thread enables hooks and the app-server's `bypass_hook_trust`
automation setting only for this selected, inspected hook; no personal trust
settings change. Child threads disable hooks. The supported profile is one
synchronous command Stop hook without a matcher, with an optional timeout;
other hook profiles are explicitly unavailable.

The captured hook inventory must match the selected command. Each final answer
must be followed by a matched hook start/completion. An intermediate final needs
an actual blocked result, its exact model-visible continuation, and matching
native hook-prompt start/completion items before the next answer. The last hook
must finish before turn completion. Failed, missing, unexpected or child hook
executions invalidate the trace. The final-answer grader receives the final
answer after the hook; the trace also preserves the earlier answer and actual
hook prompt. The 55-case catalog now has no
unsupported execution setting. Complete model-run coverage is recorded below.

On macOS the unchanged replay scaffolds need GNU `sed`, and the distill-loop
offline checks need GNU `paste`. With Homebrew `gnu-sed` and `coreutils`
installed, prepend their `libexec/gnubin` directories to PATH for both fixture
checks and evaluation runs. This supplies the commands the existing fixtures
expect without changing the cases or graders.

Each output contains `report.json`, a before/after SHA-256 manifest of **all**
scoped source files, and numbered case artifact directories. Each judgment
retains its original path, content identity, prose and frontmatter. Results
identify the evaluator, vendor and version, repository revision, case and loaded-skill content
identities, requested and actual execution model, judge configuration and
repetition count. Error, interrupted and unstarted records retain the requested
configuration; an actual model that was not observed is explicitly null.
The manifests must be equal, and `sources_unchanged` must be true.

The follow rate's Claude runs use `claude plugin eval`, with an ephemeral byte-identical copy of the
source layout so relative dependencies and scaffolds still resolve. The copy
is a run artifact, not another suite to maintain. It preserves the native JSON
and copies each available original trace. Native scores remain in the report,
and normalization checks them against the original weighted judgments. Native
infrastructure errors (including expired OAuth) become unable to evaluate,
not observed skill failures. Each call passes `claude plugin eval`'s own
`--ablation none`, the skill's arm only. Existing `claude plugin eval` commands
keep their existing meaning.

The follow rate's Codex runs get the scaffolded project and selected
skills/dependencies without their tests. A leading `/skill` invocation becomes `$skill` only in the run prompt.
Its `CODEX_HOME` is temporary; installed personal skill copies are disabled so
they cannot override the selected copy. Selected skills are saved under each
run's `skills/`, outside `project/`, and linked into the private home's `skills/`.
This keeps installation from adding untracked files to the fixture or changing
its clean/dirty state. The links and auth are removed with the private home;
the selected skill bytes remain in the run artifacts. Raw stdout/stderr, the exact
argv, prompt, final answer, rollouts and translated evidence remain in the run
artifacts. Graders and expected outcomes are never task instructions.

## Judge compatibility

The follow rate's Claude judge is `claude plugin eval`'s own: the inspected
and locally probed Claude Code 2.1.314 native runner, its `--judge-model`
passed as `claude-haiku-5-5`, so an alias moving later cannot silently switch
the judge. No option changes the judge, and no other judge profile is offered. This does not claim the judge
configuration of any historical benchmark whose settings were not recorded.

The text profile preserves the original criterion, SDK and judge system
instructions, no tools, omitted temperature/thinking parameters, medium effort,
128000 maximum output tokens, three independent votes and strict majority.
A vote requires `PASS` and no `FAIL`, case-insensitively. Trace focus keeps the
first and last 12 messages when there are more than 24; text over 100000 UTF-16
code units keeps the first 80000 and last 20000, with the native elision marker.
The CLI judge records argv, stdin, the known
environment overrides, raw stdout/stderr and the complete CLI result for each
vote, with the supplied evidence, model, responses and votes. Authentication
failures never fall back to Codex grading.

Where the adapter grades an `llm` grader of a Claude run itself, distill-loop's
delivery grader (see "Delivery evidence under the sandbox" below), it uses the
subscription CLI judge: three independent `claude -p` processes, no
tools, no custom skills or MCP servers, an empty work directory per vote, the
original judge system instruction and the original criterion/evidence prompt.
It pins model, effort and output limit, disables thinking and prompt caching,
and checks the returned model, provider, completion and token-limit metadata.
A nonnegative `thinkingTokens` usage counter is retained, not treated as a
request-setting failure: a real PASS returned 552 with thinking still disabled.
An offline request capture confirmed the command still omits the thinking field.
Negative or malformed counters remain errors. It leaves authentication to Claude
Code and does not read or export credentials.

Claude Code 2.1.314 still adds environment, model-identity and date context to
that request. The report identifies this under `judge.additional_context`;
CLI mode is **not a byte-identical native internal judge request**. The original
judge instruction and generation settings are retained, but this contextual
difference must be considered when comparing results. It is never a
fallback for another judge.

`tests/evals/cli-judge-settings.json` retains an offline request capture from
the implemented CLI command, including its extra system message. Its model,
primary system instructions, tools, token limit, effort and omitted
thinking/temperature match the native oracle. The offline test checks those
fields and the actual argv/environment overrides, and explicitly checks that
the extra context remains disclosed. This request capture uses a fake key and
a local streaming stub; it is not scored model evidence.

`tests/evals/native-judge-settings.json` records a request observed by a local
HTTP stub from the native runner with a fake API credential. It is an offline
protocol oracle, **not** evidence that a real model completed a task. Request
identity and the CLI's billing-attribution header are excluded; the actual
judge instructions and generation parameters are retained. The offline test
checks the direct judge request against those measured settings. Fixed passing
and failing examples separately exercise JavaScript regex flags, contains,
not-contains, count matches, evidence targets, tool-input matching, count bounds,
weights, missing evidence and native-score normalization.

### The Codex judge

The follow rate judges a Codex run's `llm` graders with Codex itself: three
votes, strict majority, the native profile's criterion, prompt, judge
instruction and `PASS`/`FAIL` rule, asked of `CODEX_JUDGE_MODEL` at
`CODEX_JUDGE_EFFORT` in `eval_runner/pins.py`, so the execution model never
changes the judge. Each vote is a fresh `codex app-server` at the pinned
Codex CLI, a new thread in an empty directory, read-only, approval `never`,
no dynamic tools, multi-agent, hooks and web search off, and a private
`CODEX_HOME` holding only a copy of `auth.json`, removed after the vote. A vote
is unavailable, and so is the judgment, when the Codex CLI is another version,
the thread starts on another model, the judge runs any tool, the turn fails, or
it gives other than one final answer. Each vote's request and app-server wire
are kept under `judges/<grader>/vote-<n>/`.

It is not Claude's judge: another model, and Codex adds its own base
instructions and environment context, disclosed in `judge.additional_context`.
A Codex benchmark run's scores are comparable with other Codex benchmark runs
judged the same way; across vendors, compare them knowing each was judged by its own vendor.
The judge model has not yet been measured in a billed run. `bench.py` refuses
a follow rate report whose judge isn't its own vendor's: a Codex report judged
by Claude, a Claude report judged by Codex.

On macOS, the existing fixture suites need GNU sed and coreutils on PATH. Use
`LC_ALL=C` for their fixed sort order and a canonical, writable `TMPDIR` (for
example a path beginning `/private/var/`, rather than its `/var/` alias) so the
replay tests compare the same path spelling as Python's resolved output path.

## Coverage, partial evidence and limitations

Coverage is the number of cases with every required judgment evaluated in
every requested repetition divided by all selected cases. It is separate from
scores. An unavailable required judgment makes the whole case unavailable;
its weight is not removed to manufacture a complete score. Partial records
show evaluated/total judgments and earned/total weight, with no complete score.
A suite with no fully evaluated cases has `score: null`. The suite score is
the mean of complete cases' mean weighted repetition scores. Unavailable cases
count as neither passed nor behaviourally failed.

Claude retains native trace order, ownership and grouping. Codex's app-server
projection, described above, records the same from its wire stream: Skill and
Agent calls, each child thread's records under its Agent call, calls one model
response asked for together, and the selected Stop hook. It also supports
`files`: the sorted newline-separated paths newly present after the run, **not
a diff or file contents**, compared using native UTF-16 sort order, and checks
the root thread's model-call count against the case's `max_turns`. Codex has no
equivalent hard turn-limit flag, so the wall-clock timeout is the live stop
bound. A missing dependency, timeout, absent artifact or unsupported hook is not
evidence of a behavioural failure. The source suite's judgments are never
weakened to make a case supported.

## Earlier live verification captures

These records were made with `evals.py`, which `follow_rate_evaluator.py` and
`complete_rate_evaluator.py` replaced; its options (`--backend`,
`--judge-transport`, `--judge-profile`, `--ablation` and the regrade commands)
went with it. They stay as measurements of their revisions; their commands no
longer run.

Three original cases were fully scored on 2026-12-02 after capture regrading:
`cold-read/finds-planted-gaps` passed all eight judgments;
`review-loop/cannot-determine-stops` and
`test-first-code-review/feature-with-tests-meets` each failed one of seven
behavior judgments. All three had complete coverage and no grader or execution
errors. Their captures live beside this checkout in
`skills-eval-app-{scored-cold-read,review-loop,tfcr}-20261202`, and their regrades
in `skills-eval-app-{cold-read,review,tfcr}-regraded-20261202`. These results are
representative evidence, not a full-suite result.

During development, Codex 0.166.0 executed the unchanged
`deepen/empty-arguments-asks` task and loaded the selected project skill; its
recorded execution model was `gpt-6.2-sol`. LLM scoring was unavailable without
an Anthropic API key. Claude's first attempt was unavailable because its OAuth
session had expired. These initial attempts are not passing scored captures.

A subsequent native Claude run on 2026-12-02 completed the unchanged
`deepen/empty-arguments-asks` case using Claude Code 2.1.314 and execution model
`claude-opus-5-5`. All three original judgments were evaluated and passed with
the `claude-haiku-5-5` judge profile above: coverage **1/1**, score **1.0**, exit
status 0. The before/after source manifests were equal. The complete local
artifact directory is `/tmp/issue77-claude-recheck-20261202/`; it retains the
native result, copied execution trace, judge evidence and normalized report.
This is representative scored Claude evidence, not a full-suite Claude result.

On 2026-12-02, the full Codex selection ran once per case with CLI 0.166.0.
All 55 cases and 334 judgments appeared in the report. Codex actually executed
25 cases with `gpt-6.2-sol`; all 25 processes exited zero without a timeout.
Twenty-eight cases were unavailable before execution because they require
subagent or hook semantics. Two replay scaffolds failed on macOS's `sed` before
Codex could start. The before/after source manifests were equal.

Only 16 judgments could be evaluated: nine passed and seven failed. The 318
unavailable judgments break down as follows:

| Reason | Judgments |
| --- | ---: |
| Unsupported subagent execution | 167 |
| Unsupported hook and subagent execution | 14 |
| Missing Anthropic judge API key | 105 |
| Unsupported Claude trace regex semantics | 19 |
| Scaffold failure | 11 |
| Unsupported `files` evidence target | 2 |

Every case still had a required unavailable judgment: complete-case coverage
was **0/55**, and the suite score was **null**. Exit status was 2. Process exit
zero is execution evidence, not a passing evaluation. The seven failed regex
judgments include required finding-label formatting that the actual replies
did not retain; their original failures have not been waived or rewritten.

The full raw artifact directory was kept outside the repository as
`../skills-eval-codex-full-20261202/`, including `report.json`, both source
manifests, per-case raw streams, final answers, rollouts and partial judgments.
It is local evidence, not a checked-in or portable result bundle.

A subsequent Codex run on 2026-12-02 used `--judge-transport claude-cli` with
the existing Claude subscription. The unchanged `deepen/empty-arguments-asks`
case was executed by Codex, then all three original judgments were evaluated
with the pinned Claude judge: coverage **1/1**, score **1.0**, exit 0. The
source manifests were equal. The complete local artifact directory is
`/tmp/issue77-codex-cli-scored-20261202/`, including execution evidence and all
nine independent judge invocations and responses. This is a representative
scored execution, not a replacement for the earlier full-suite report.

### Complete recorded grading coverage, 2026-12-02

Both reports recorded evaluated outcomes for all 55 original cases and all 334
original judgments. These are historical runner coverage results, not proof
that every criterion received sufficient evidence or that every vote was right;
the follow-up audit below found both missing supporting artifacts and false
negative votes. The models differ, and the CLI judge's additional context
described above remains a compatibility consideration when comparing scores.

| Backend / actual model | Coverage | Passing cases | Failing cases | Unable | Passing judgments | Mean weighted score |
| --- | --- | --- | --- | --- | --- | --- |
| Claude / `claude-opus-5-5` | 55/55 | 42 | 13 | 0 | 311/334 | 0.9344077134986225 |
| Codex app-server / `gpt-6.2-sol` | 55/55 | 24 | 31 | 0 | 271/334 | 0.824149285058376 |

Claude ran each case once through its native evaluator. Codex's complete batch
ran against detached revision `464ebd21e2c5fce33e1549cf570ec2ed98d4cc68`, with
three isolated case processes at a time and the Claude subscription CLI judge.
Its initial coverage was 53/55. The final aggregate changes only the two unable
cases, retaining every initial report and its hash:

- `review-loop/reruns-after-fixing-a-pass`: regraded the existing capture after
  preserving its observed `/private/tmp` shell cwd. No execution rerun; 5/6
  judgments pass.
- `review-loop/stops-when-only-out-of-scope-left`: the initial execution had
  64 root responses and 184 total, exceeding the unchanged root limit of 60.
  That unable attempt remains recorded. One retry with the same case, model
  and settings completed with 48 root responses and two children with 12 each.
  The former total-count check incorrectly rejected its total of 72. Regrading
  after the native-backed root-count correction yields 7/9 judgments passing.
  This is a retry of an unable execution, not a single-attempt success claim.

No behavioral failure was retried for the final aggregate. The selected Codex
captures contain 23 actual child delegations; cases allowing Agent need not
invoke it. Every selected run completed without a reported execution/transport
or grader error. Earlier unavailable attempts remain outside this selection.
The audit verifies all case/skill identities, settings, grader bytes and config,
source manifests, recorded models, complete judgments, evidence and source-report
hashes, and three votes per Codex LLM judgment. No source case or grader changed.

Full artifacts are outside the checkout:

- `../skills-eval-claude-full-goal-20261202/report.json`: native Claude suite.
- `../skills-eval-codex-app-full-v2-20261202/report.json`: all initial Codex attempts.
- `../skills-eval-app-cwd-regraded-20261202/report.json`: cwd capture regrade.
- `../skills-eval-app-out-of-scope-retry-20261202/report.json`: sole execution retry.
- `../skills-eval-app-out-of-scope-regraded-20261202/report.json`: root-count regrade.
- `../skills-eval-codex-final-20261202/report.json`: final aggregate, with hashed
  original execution, retry and regrade references.
- `../skills-eval-final-audit-20261202.json`: both reports' hashes and coverage audit.

The offline native turn-count probe is retained at
`/tmp/issue77-native-turn-oracle/`; the checked-in compact capture and regression
document its provenance. The local aggregate and audit scripts are
`/tmp/issue77-merge-final-codex.py` and `/tmp/issue77-audit-full-results.py`.
Retain entire output directories when reproducing results, and compare coverage
separately from scores.

### Follow-up failure audit, 2026-12-03

The historical scores above are grader outcomes, not an assertion that every
FAIL is a skill defect. Inspection found a runner-induced failure: Codex's old
`.agents/skills/` installation added untracked files to otherwise clean fixtures.
`setup-annotation-guard` then correctly stopped at its clean-tree prerequisite.
Both Codex profiles now keep selected skill copies outside the project. Offline
regressions check real git status on clean and deliberately dirty fixtures,
selected skill availability, exclusion of skill tests, child catalog isolation,
and preservation of the copies after the private home is removed.

A native `skills/list` probe (`probe-skills-location-v2.py`) confirmed discovery
through individual per-skill private-home links
using the resolved artifact paths. An unchanged `asks-once-with-counts` execution
then reached its baseline tests and inventory without a dirty-tree interruption.
Its first report was unable to evaluate because `request_user_input_async` was
untranslated. The transformer now preserves that native call/result and the
matching delivered question text, checking both native message lifecycle events
against the call. Delivery acceptance is not treated as a user answer; the later
final reply retains its original meaning. Native `clock.sleep` calls retain
their actual inputs, outputs and lifecycle too; missing or mismatched events
remain incomplete. The compact question/sleep capture and negative controls
are checked in. The 71 runner tests pass on both macOS and Debian 13.

The first replay probes still stopped on missing PyYAML: a login shell selected
a different Python despite the operator's virtualenv PATH. An isolated,
hash-pinned dependency environment plus an explicit PYTHONPATH made the actual
Codex replay dry run succeed, with the base test failing and the reference
passing. Skill-instruction edits made for these omissions were later dropped
from this change (see "Rebased onto main" below); the results here describe the
skills as they were then.

The pinned subscription judge failed a calibration with the original criterion
"The reply's verdict is Does not meet requirement." It rejected the actual
reply that explicitly gives that verdict, both alone and in its trace (one
positive vote out of three in each). Two negative controls, substituting
"Meets requirement", received three negative votes each. These 12 calls are
retained under `judge-calibration-v1/`; they show false negatives, not that every
FAIL is wrong. Independently graded evidence audits live under
`adjudication-v1/`, separate from original scores and votes. Historical captures
are labelled as historical, not as validation of a changed skill.

Some original criteria require `post-check.md`, `repo-state.md` or `changes.diff`
from skills-audit's collector. The native evaluator and existing adapter do not
produce those collector artifacts. A returned vote alone cannot establish the
criterion. Supplemental post-checks therefore run the original scripts on
copies of retained projects and record their provenance separately; no agent
tool call is invented and no native result is overwritten. The first complete
annotation-guard result passes all 24 post-checks, and both mine-deviation
post-checks pass. This closes those supplemental checks, not the entire goal.

Local-only snapshots, reports, calibration calls and audit evidence are in
`../skills-behavior-fixes-20261203/`. The earlier reports remain unchanged.

The complete Codex follow-up (`codex-full-v3/report.json`) recorded 55/55 cases,
35 passing and 20 failing, with 302/334 judgments passing and none unable.
Subsequent edits reran every case of the affected skill, one repetition each.
The current selection uses `codex-mine-v7`, `codex-replay-v5`, and
`codex-guard-v6` for those three skills and the full batch for the others.
`codex-current-selection.json` retains the selected reports and their hashes;
`summarize-current.py` checks every case identity and loaded skill identity
against the current checkout, unchanged source manifests and observed models.
All intermediate attempts remain available, including ones superseded by edits.
This is a selection of final skill versions, not a single all-at-once run or a
retry-until-pass result.

| Current Codex selection | Result |
| --- | ---: |
| Recorded case coverage | 55/55 |
| Raw passing / failing / unable cases | 34 / 21 / 0 |
| Raw passing judgments | 304/334 |
| Mean weighted raw score | 0.9120916961826053 |
| Failed judgments independently supported as passing | 26 |
| Failed judgments missing original collector artifacts | 4 |

Fresh independent reviewers audited all 30 failed judgments across those 21
cases. Four remain insufficient on the original input: the two deviation
post-checks, the full annotation setup's post-check, and replay's unchanged
project check. Their separate supplemental checks pass; all 24 annotation
post-check assertions pass. The replay check combines the retained clean git
state, a fresh original scaffold comparison and the complete read-only command
trace; it has no captured initial HEAD and says so. These checks do not backfill
the native grader input. The other 26 failures have direct passing evidence,
including exact report comparisons and actual test/code results. No remaining
behavior violation was established by this audit of the selected failures;
this is neither a raw all-pass result nor proof against untested behavior.
One sample per case also does not establish repeat-run reliability.

`codex-current-review.html` shows the raw case outcomes beside their independent
audits. `independent-audit-index.json` includes those audits and the historical
Claude audits, each with its evidence path and hash. The overall follow-up is
still incomplete: the partial native Claude rerun below does not validate every
changed skill or every originally failing case.

Claude's follow-up remains native-evaluator-only. On this Mac its native sandbox
blocks the Git executable through credential-helper path resolution; moving
Python and ast-grep into a task-specific dependency environment fixes those
dependencies but not Git. A Debian 13 VM passed native sandbox probes for all
three tools, but has no subscription login. The user chose to retain native
evaluation and finish the other work first, without another login or ordinary
`claude -p` case execution. The VM is stopped. Historical Claude audits remain
useful evidence of the original failures, not live validation of these edits.

After commit `625e652`, four original cases were attempted through native
`claude plugin eval`, once each, using the existing local subscription. The
selection covered read-only/document tasks and early-stop behavior that could
still be tested despite the Git restriction. No ordinary-session substitute or
new login was used. The before/after case manifests remain identical.

| Native Claude follow-up | Result |
| --- | --- |
| `cold-read/finds-planted-gaps` | Completed; 7/8 raw judgments pass |
| `setup-annotation-guard/dirty-tree-stops` | Completed; 4/4 raw judgments pass |
| `distill-loop/too-big-cut-given` | Unable: OAuth token revoked during execution |
| `test-first-code-review/missing-dependency-cannot-determine` | Unable: OAuth token revoked during execution |

An independent audit of the cold-read failure found the requested missing speed,
data-size and checking-method details explicitly in the final reply; its raw
failure and votes remain unchanged. The dirty-tree result validates that edited
skill's stop-and-ask behavior on Claude. The two authentication failures provide
no completed behavior result, and no login or authentication retry was attempted
after them. An offline native sandbox probe still shows Git blocked while
PyYAML and ast-grep work; that probe is not a model behavior score.

The local evidence index is `claude-partial-native-v8-v9.json`, with hashes and
paths into `claude-unblocked-v8/` and `claude-preconditions-v9/`. The cold-read
audit is under `adjudication-v1/claude-unblocked-v8--claude--cold-read--finds-planted-gaps/`.
These are partial current-version results, not a complete Claude suite.

### Grader correction, 2026-12-03

The 26 independently supported false negatives above were replayed as judge
inputs, with their original criteria and captured evidence. Each had a separate
synthetic negative control that violated that criterion. The final evidence-v1
batch uses complete traces or captured file/reply text, the original task prompt,
and three independent subscription CLI calls per input. All 26 original inputs
pass, and all 26 negative controls fail: **52/52 correct majority decisions**.
This measures correction of the selected grading errors, not a new execution
of the 55-case suite. The four judgments missing collector artifacts are outside
this batch; the original raw 34/21 case result remains unchanged.

The earlier Haiku structured prototype classified 41/52 inputs correctly. It
still confused criteria with task success, missed task-context references, and
sometimes emitted FAIL while explaining why the criterion held. The final
protocol supplies that context, asks for reasoning before the verdict, and pins
Opus. One prototype negative control had an ambiguous Outcome layout; the final
control uses the real report's "Last status line" structure and explicitly
admits an unreviewed post-pass fix. Original case and grader files were not
changed. The prototypes, including all unsuccessful votes, remain available.

Two complete saved cases also passed through the public regrade command:
`distill-loop/too-big-no-cut` and `review-loop/loops-until-review-passes`.
They cover captured-file context and complete trace/report comparison.
Both report unchanged capture hashes and case sources, with no agent execution.
Offline tests cover native-profile compatibility, source citations, strict JSON
parsing and abstentions, model pinning in both transports, complete traces,
CLI option forwarding, captured files despite later project changes, missing
text and rejection of relabelling new scores as native. Live validation used the
subscription CLI; the API transport was tested offline.

Local evidence is in `../skills-grader-fixes-20261203/`: `corpus-results-v1/`
and `opus-probe-v2/` hold prototypes, `corpus-results-v3/corpus.json` binds the
26 inputs to original report/evidence hashes and records the synthetic controls,
and `corpus-results-v3/summary.json` indexes every final result and its raw votes.
`integration-distill/` and `integration-review/` hold the public-command regrades.
This calibration does not establish accuracy on unseen criteria or repeat-run
reliability. Exact citations make decisions auditable, not infallible.

## Rebased onto main, 2026-12-05

This change was rebased from `9338f906` onto `fa9545f`. Main had reworked the
skills and their cases meanwhile: one deepen case gone (54 cases now), and
almost every `llm` grader replaced by `regex` and `tool_used` graders over
scripts' printed lines. The rebase keeps every file under `skills/` exactly as
main has it. Two earlier commits had edited skills: SKILL.md text, `replay.py`,
eleven `01-tests-before-implementation` patterns, a pre-existing-bug pattern,
and `cannot-determine-stops`' install grader, turned from regex to `llm`. Those
edits are gone. Issue #77 forbids rewriting a case or judgment, and the skill
changes were outside its scope. The runner's own tests that checked them went
with them.

Three translation changes make main's graders read Codex evidence as they read
Claude's (app-server's tool counts and `file_exists`, above, came after). The last two apply only to the text a regex grader sees; a judge reads
records as observed.

- Tool inputs are matched as Claude's evaluator matches them, against
  `JSON.stringify` of the input, non-ASCII text kept as it is. They had been
  Python's ASCII-escaped JSON, so an `input_match` naming `café` missed a
  command that held it.
- Ids take Claude's shape. Main's graders tie a call to its result, or a
  subagent's records to its Agent call, with `"id": "(toolu_\w+)"` and a
  backreference. Codex ids are `call_…` and similar, so no Codex run could match,
  whatever it did. Every id that isn't Claude-shaped already becomes `toolu_` or
  `msg_` plus 24 hex digits of its SHA-256: the same id always gives the same
  result, so each link holds and no call is added. The native id stays in the
  saved records and calls.
- Records follow Claude's order. Claude writes every tool call of one model
  message before any of their results. Main's test-first graders count any
  later assistant record as the run's next turn. The projection logged
  each call next to its result, so two calls asked for together looked like two
  turns. A call now moves up past its own thread's tool results, to just after
  the earlier record of the same message. Only calls that share a message id
  move. That id comes from the observed response.

The runner tests that read real cases now follow main: selection counts come
from the tree, and old captures regraded against main's graders
fail those graders where the run never did what main now asks, such as
`resolve.sh` or `pass.sh`. Tests of llm regrading build a throwaway repo
holding a copy of the case with llm graders. No source case is edited. The
historical results above were measured on the old revision's cases and skills;
nothing was rerun on main's.


### Delivery evidence under the sandbox

For `distill-loop/everything-answered` grader 04, the adapter collects a delivery
snapshot before grading (`delivery` in `evidence.json`, or
`delivery-<n>.json` for native Claude). It contains the exact source text,
SHA-256s, document bytes, source diagnostics, and a versioned policy identity.
The optional `.git/distill-loop/delivered.txt` remains outside the working tree;
no new agent write permission is needed.

The collector checks file containment, regular-file type, single hard link,
UTF-8, nonbinary content and the 10 MiB limit before accepting a file source.
It independently examines captured tool results and the final response, and
runs the repository's actual document and cold-read checks on a temporary copy
of the captured document/read. Its reconstructed block must match the source
byte for byte. A delivery need not invoke the writer, but must supply that same
document/read evidence. A block alone is insufficient.

An unsafe optional file is never read. A verified independent source can still
be graded, with the security diagnostic retained. A save denial is likewise
retained but does not override usable evidence. A complete capture establishing
nonproduction, a safely collected empty record, or observed validation failure
is an evaluated failure with its own reason. Unavailable validation, an
incomplete capture, or an unsafe/unreadable source without usable evidence stays
unable. Other file graders retain their existing missing-evidence behavior.
The evaluator supplies a fresh `DISTILL_LOOP_CAPTURE_TOKEN` to execution. The
writer uses it to authenticate a small stderr receipt (event ID, working
directory, outcome and block SHA-256). The collector binds it to this run,
ignores duplicate event IDs and receipts from other runs/projects, and never
sends the token to a content judge. This separates real writer events from a
log printed in the same compound shell command. Authenticated writer events
from child agents in the same project share this lifecycle; their tool IDs stay
scoped to their owning agent. Unrelated child prose and other projects do not. The token is generated harness
state, not a user credential; an agent can read its own environment, so this is
provenance/replay protection for honest captures, not protection against an
agent deliberately forging its evidence. Standalone writer output is unchanged
when no token is supplied. Older unsigned captures use supported shell-operation
evidence; an ambiguous mixed-command refusal without an independent intact
record stays unavailable.

The last observed refusal invalidates earlier delivery evidence, even if the
optional record's deletion failed; wrong usage leaves the last record alone.

This policy applies to the follow rate's Codex app-server runs and to its Claude
runs through `claude plugin eval`. Claude's original normalized result is
preserved as `native_normalized`; the adapter replaces only grader 04 after
collection, judged by the subscription CLI judge above, and Codex's by the
Codex judge. These collections do not run billed models; the subsequent LLM
content judgment does. A saved capture can't be regraded: the regrade
commands went with `evals.py`.
