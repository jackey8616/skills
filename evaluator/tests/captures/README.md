# Captured execution, not a scored pass

`native-created-files.json` records an offline invocation of the installed
Claude Code 2.1.314 evaluator's native file walker and created-path difference.
It covers an edit, deletion, ignored new file, dangling symlink, empty directory,
and Unicode names whose UTF-16 and code-point sort orders differ. It is an oracle
for path-list semantics, not a model evaluation.

`codex-app-agent.json` retains selected wire records from the live app-server
cold-read probe on 2026-12-02. It contains actual plaintext Skill/Agent arguments,
actual parent/child IDs and results, and parallel shell operation groups. Setup
metadata and unrelated notifications are omitted. The `process` field is a test
double: the original probe did not persist a process summary. Later scored runs
persisted the full transport lifecycle. Mutation tests use explicitly synthetic
patch, wait, missing-evidence and contradictory-record variants.

`claude-judge-nonzero-usage.json` is an actual Claude Code 2.1.314 CLI judge result
from the original cold-read app-server run. Its valid PASS reports 552 thinking
tokens despite the unchanged thinking-disabled request. The regression preserves
that usage metadata and checks the requested settings; it does not manufacture a
vote or alter the judgment criterion.

`codex-app-add.json` records native file-change start/completion notifications and
the resulting file bytes from a separate Codex 0.166.0 apply_patch probe. The add
operation's `diff` field is the complete new content, without unified-diff
prefixes. Tests use that representation with the unchanged requirement graders
to prove that both required and prohibited written text remain observable.

`codex-app-stop-hook.json` retains the original native Stop-hook probe's request,
response-boundary, hook lifecycle, raw hook prompt and native hook-prompt item
records. The selected original stop.py ran against a dirty throwaway repository,
blocked the first final answer, and allowed the answer to its prompt. The process
summary is captured. Reasoning content and unrelated setup metadata are omitted;
the small `hook_plan` test input is assembled from the captured inventory's
command and source path, not a claim that the probe saved a production plan.
Negative tests corrupt individual lifecycle and prompt records, remove evidence,
or substitute another command. The full unfiltered probe was kept on the machine
that ran it and is not in this repository; this capture is what can be checked.

`codex-app-shell-cwd.json` contains an actual native shell start/completion pair
from the full app-server run's `review-loop/reruns-after-fixing-a-pass` case. Its
working directory is `/private/tmp`, outside the fixture, and the command/output
are unchanged. The trace retains that observed cwd alongside the literal command;
it does not synthesize a `cd` prefix. The regression also rejects disagreeing
start/completion directories.

`native-agent-turn-budget.json` records an offline Claude Code 2.1.314 probe
against a local fake Anthropic endpoint, with an isolated configuration and no
real model. The parent has `--max-turns 2`; its actual Agent invocation starts
an `oracle-worker` with `maxTurns: 5`. The child performs three real Read calls
and a fourth final response, then the parent finishes on its second response.
The native result is success with `num_turns: 2`, demonstrating that child
responses do not consume the parent's limit. Request counts, selected native
result fields and exit status are retained. The full probe, with its argv,
requests, stdout and driver, was kept on the machine that ran it and is not in
this repository; this capture is what can be checked. Runtime tests use these measured counts;
regrade tests add explicitly synthetic child response boundaries, then move
them to the root, to check both sides of the original limit. No fixture variant
is represented as a live evaluation.

`codex-app-questions.json` contains the actual call, native message start and
completion, and tool result for `request_user_input_async` in the 2026-12-03
`setup-annotation-guard/asks-once-with-counts` execution. The native message has
`delivery: async` and `phase: final_answer`; its acceptance means delivery, not
a user response. The trace keeps its actual question text and native tool name
without substituting it for the subsequent final reply. Regression tests
transplant these records into the existing Agent capture with synthetic
thread/turn routing and reject missing or contradictory delivery records.
The same capture retains the subsequent native `clock.sleep` call and its
actual completion result. It remains `Codex:clock.sleep` in the trace; no shell
operation or user response is inferred from waiting.

`codex-app-full-run.json` keeps single records from the first full app-server
run, Codex CLI 0.166.0 and gpt-6.2-sol on 2026-12-05 at `--concurrency 8`:
an `error` notification Codex retried (`willRetry: true`, a 429), a
`configuration_update` response item, the six question records of
`review-loop/asks-to-commit-the-requirement` (a call Codex couldn't parse and
its failure output, then a call delivered with `"options": null`, its message
start and completion, and its output), and a native `collaboration.spawn_agent`
call. The home directory in paths is renamed and the spawn call's ciphertext is
cut; nothing else is changed. Regression tests route them into the Agent
capture's root turn, as the questions capture is, and change them to show what
the projection still refuses.


`codex-app-mcp.json` is explicitly synthetic, for the then-pinned Codex 0.166.0
protocol. Its field names and failed status/result/error shapes were checked
against the three local failure records of benchmark run 6 (then called period 6), described in issue #124, on
2026-12-06. No private record, account ID, connector/link ID, task content, issue
body or original directory is copied into this fixture. The approval-denial
message is protocol text; the API-error text and all arguments/results are
synthetic. Success is synthetic and was not measured against a live connector.
`test_mcp.py` inserts these pairs into the existing Agent capture with synthetic
model-call/response IDs and thread/turn routing. Negative variants remove,
duplicate, reorder, or contradict pairs, ownership and grouping. Question
variants use the existing measured question capture. The adapter integration
uses an offline transport/account substitute advertising connector tools; it
checks non-exposure in both arms and delegated threads and replays historical
MCP evidence independently of that policy. It does not call an account or a
model. On the installed pinned CLI, the offline commands `codex features list`
and `codex -c features.apps=false features list` reported `apps stable true` and
`apps stable false`, respectively. No live-account exposure probe was run.
Direct model-to-MCP calls outside an observed exec, ambiguous concurrent exec
ownership, MCP completion after its exec has yielded, and a Claude-equivalent MCP trace format remain unmeasured and are
not declared equivalent. The original private captures are not test dependencies.

A read-only reconstruction of the three private failure captures of benchmark run 6 after
this change retained all three root final answers and their failed MCP outcomes,
with complete supported-tool call accounting. No model was rerun or judge called;
this checks evidence reconstruction, not a new score. Their trace regexes remain
unavailable under the explicit MCP equivalence limitation.

## Codex 0.177.1 and GPT-6.3 Astra

The `codex-astra-{follow,with,without}.json` files are reduced **actual**
app-server captures from the 2026-12-11 issue #155 compatibility validation on
macOS. All three requested and recorded `gpt-6.3-astra` through `codex-cli
0.177.1`. The follow capture is `distill-loop/everything-answered`; the other two
are the two arms of `test-first-code-review/feature-with-tests-meets`. Unlike the
older Agent capture, these keep actual process summaries. They retain actual
Skill/Agent arguments and results, child links, shell operations, response
boundaries and final answers. Tests replay these records and separately mutate
missing starts, contradictory commands, unknown operation types, process/stdout
integrity and child links. Those mutations are synthetic, never live observations.
The older hook, patch, question and MCP fixtures keep their original provenance;
they were not recaptured or relabelled as 0.177.1 observations.

Reduction removes unrelated notifications (including token streaming and account
metadata), reasoning, tool inventories and non-assistant context messages.
Thread creation responses retain only thread ID and model; turn completion omits
the redundant items array. Internal message metadata is removed. The home prefix
is consistently renamed `/Users/eval`; IDs, tool arguments/results and process
outcomes otherwise remain as observed. `source.wire_sha256` identifies each full
local wire log before reduction. Offline tests need only the retained captures.

`codex-astra-validation.json` contains excerpts of the two actual evaluator
reports: CLI, requested and recorded execution model, source identities, outcomes,
grader results, evidence completeness, and the LLM judge's profile, request thread,
responses and three votes. The judge is still `gpt-6.2-sol` at `low` through CLI
0.177.1, independent of the execution model. Each report's relative local path and
SHA-256 identify the full report under the operator's `TMPDIR`; these private full
reports are not test dependencies. Source revision is the base commit plus the
uncommitted issue #155 changes, not a clean benchmark commit. Complete rate
started with the pin update before the shared-scaffold fix; follow rate includes
that fix, which its selected case needs.

The two live commands, after putting CLI 0.177.1 and the documented prerequisites
on PATH and setting TMPDIR outside the repo, were:

```bash
python3 evaluator/follow_rate_evaluator.py skills/distill-loop/tests/evals/everything-answered \
  --vendor codex --model gpt-6.3-astra --runs 1 --output issue155-follow-2
python3 evaluator/complete_rate_evaluator.py skills/test-first-code-review/tests/evals/feature-with-tests-meets \
  --vendor codex --model gpt-6.3-astra --runs 1 --output issue155-complete-2
```

Follow rate evaluated all 11 graders (10 deterministic, one LLM) and passed.
Complete rate reached the outcome in both arms. All three executions had complete
supported evidence without protocol, isolation or missing-evidence errors. This
is one repetition per case/arm, not a full benchmark or a performance estimate;
no dashboard scores were written. An earlier follow attempt failed before model
execution because the shared `tests/fixture` scaffold was not copied; its fix has
an offline regression. An initial complete-rate selection had no baseline prompt
and selected zero cases; it is not counted as validation.

## Antigravity CLI 1.5.30

The `agy-{tools,child,child-skill,slash,stop-hook,turn-limit}.json` files are reduced
**actual** runs of `agy` 1.5.30 on macOS, all with `gemini-4-hydrogen-low`, from the
probes of 2026-12-14 and 2026-12-15 that the adapter was designed on. They were not
evaluator runs, and none was graded.

| File | What the run did |
|---|---|
| `agy-tools.json` | A file written, a file edited and a command, in the root. |
| `agy-child.json` | A subagent under the sandbox, with refused reads and writes in the root and in the child, and a command that finished in the background. |
| `agy-child-skill.json` | Commands and a refused edit in the root, and a child that loads a skill by reading its `SKILL.md`. |
| `agy-slash.json` | A prompt that opens with `/<skill>`, which agy expands. |
| `agy-stop-hook.json` | review-loop's `stop.py` behind a wrapper: one stop blocked, the next let through. |
| `agy-turn-limit.json` | A `PreInvocation` hook that ends the run before its fourth model call. |

Each holds the stream's `init` and `result` events, the whole transcript of the root
and of every child, and the hook payloads where the probe logged them. `source` names
the probe, and `transcript_sha256` identifies each full local transcript before
reduction. Reduction removes the agents' tool inventories and the model's thinking,
and cuts git's `Committer` line from a command's output. The home prefix is renamed
`/Users/eval`, the probes' temporary directories `/private/tmp/agy` and
`/var/folders/xx/eval/T`, and conversation ids are numbered in order of appearance.
Tool arguments, results, token counts and order are as observed.

What is synthetic: the tests' changed copies of these records (a `manage_task` call, a
root's message to its child, a result in an unknown form or with no call, an unknown
tool, step or message, a missing transcript, a child with no answer or two, a background
command that never ends, calls naming two models, an empty final text), and the hook
records of captures whose probe logged none. Every run in `test_agy_run.py`, every judge vote
there, and every run the server or the quota ended is made up by `agy_stand_in.py`.
The HTTP 503 retries in `agy-tools.json` are as observed.

`agy-validation.json` holds excerpts of six actual evaluator reports of 2026-12-16,
on macOS through `agy` 1.5.30, all requested and recorded as `gemini-4-hydrogen-low`,
one repetition each: outcomes, grader results, the LLM grader's judge and its three
votes, each run's calls in order by name (`in_child` for a subagent's), each stop and
what the case's hook answered, in the last each subagent call the adapter's hook checked
(`tool_checks`), tokens, retries, and evidence completeness. Each report's
path and SHA-256 identify the full report under the operator's `TMPDIR`; these private
full reports are not test dependencies. The source is the base commit plus the
uncommitted Antigravity CLI changes, not a clean benchmark commit. With `agy` 1.5.30,
`ast-grep` 0.39.5 and `node` on PATH, and `TMPDIR` and `EVAL_AGY_RUNS_DIR` set as
README says, the commands were, in order:

```bash
python3 evaluator/complete_rate_evaluator.py skills/test-first-code-review/tests/evals/feature-with-tests-meets \
  --vendor agy --model gemini-4-hydrogen-low --runs 1 --output agy-complete-1
python3 evaluator/complete_rate_evaluator.py skills/test-first-code-review/tests/evals/feature-with-tests-meets \
  --vendor agy --model gemini-4-hydrogen-low --runs 1 --output agy-complete-2
python3 evaluator/follow_rate_evaluator.py skills/distill-loop/tests/evals/everything-answered \
  --vendor agy --model gemini-4-hydrogen-low --runs 1 --output agy-follow-1
python3 evaluator/follow_rate_evaluator.py skills/review-loop/tests/evals/stop-hook-asks-to-commit \
  --vendor agy --model gemini-4-hydrogen-low --runs 1 --output agy-follow-2
python3 evaluator/follow_rate_evaluator.py skills/setup-annotation-guard/tests/evals/asks-once-with-counts \
  --vendor agy --model gemini-4-hydrogen-low --runs 1 --output agy-follow-3
python3 evaluator/follow_rate_evaluator.py skills/review-loop/tests/evals/stop-hook-asks-to-commit \
  --vendor agy --model gemini-4-hydrogen-low --runs 1 --output agy-follow-4
```

- `agy-complete-1` is a lost attempt, kept: both runs ended normally and were then
  unable, through a fault of the adapter's, not of the server's. It compared agy's
  built-in skills by the name in their `SKILL.md` too, which for two differs from the
  folder the `exclude` list names. Its run with the skill also showed that the sandbox
  kept commands from the skill's own scripts (exit 126). Both are fixed, with offline
  regressions.
- `agy-complete-2` reached the outcome on both sides, the skill's script run included.
- `agy-follow-1` evaluated all 11 graders, one of them an LLM grader with three votes.
  It failed `10-list-is-the-readers`, which looks for two lines in the reader's answer
  where this reader wrote one.
- `agy-follow-2` shows the Stop hook fire at the root's two real ends, blocking the
  first, and the reviewer's Skill call in the child. It failed three of 8 graders: the
  model tried to commit when the hook asked it to.
- `agy-follow-3` ran the skill's `ast-grep` scripts. It failed one of 15 graders,
  `11-changes-nothing`, which allows a Write in Claude Code's scratch directory but not
  in agy's, `~/.gemini/antigravity-cli/brain/<conversation>/scratch`.

- `agy-follow-4` is the case of `agy-follow-2` again, after the adapter's hook began to
  refuse a web search and any subagent but the run's own. The hook saw the one subagent
  call, with `TypeName` `bench-sub`, and let it through; the stops, the child's Skill
  call and the three failed graders are as in `agy-follow-2`. No live run asked for
  another subagent or a web search, so a refusal is shown by the offline tests alone.

The first five ran before the adapter gave a Skill's and an Agent's result as a list of text
blocks, as a Codex run's are. Read again from the same saved transcripts after that
change, offline, every run has the same calls and last message, and every deterministic
grader the same verdict; the LLM grader reads the delivered block, which didn't change.

The last five gave a usable grading or outcome for every run, with complete evidence
and no infrastructure, protocol or isolation error. Their 12 retries are busy-server
answers (HTTP 503) that agy waited out by itself. As on Codex, the sandbox keeps a
run's `.git` read-only. This is not a full benchmark or a performance estimate, and no
dashboard scores were written.
