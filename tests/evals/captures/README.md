# Captured execution, not a scored pass

`codex-empty-arguments.jsonl` is the original stdout event stream of Codex CLI
0.166.0 running the unchanged `deepen/empty-arguments-asks` case on 2026-12-02.
The selected project skill was loaded via `$deepen`; the rollout's turn context
reported `gpt-6.2-sol`. The final answer is a real model response. The original
case and skill were at revision 9338f9064dc94211bb480505bb3bdde4b49e6a35.

No LLM judgment ran: ANTHROPIC_API_KEY was absent. This capture proves execution
and event parsing only. It does not establish a passing case, native Claude
execution, or full acceptance. Later representative Claude and Codex executions
were fully scored; the Codex run used the explicit Claude subscription CLI judge
transport. Its additional runtime context and the locations of the complete
captures are described in docs/evaluations.md.

`native-created-files.json` records an offline invocation of the installed
Claude Code 2.1.314 evaluator's native file walker and created-path difference.
It covers an edit, deletion, ignored new file, dangling symlink, empty directory,
and Unicode names whose UTF-16 and code-point sort orders differ. It is an oracle
for path-list semantics, not a model evaluation.

`codex-shell-rollout.json` comes from a separate live Codex 0.166.0 probe on
2026-12-02 that ran `printf FIRST` and `printf SECOND` in separate calls. It keeps
the stdout events and selected original rollout records; token records retain
only response IDs. No grader or skill case was used. Offline mutation tests
explicitly change this capture to exercise missing evidence, order and grouping;
those variants are test doubles, not live execution claims.

`codex-agent-tree.json` and `codex-agent-no-child.json` retain selected records
from the unchanged `cold-read/finds-planted-gaps` and `cold-read/no-document-asks`
Agent experiments on 2026-12-02. Session metadata is reduced to identity fields,
token usage to response IDs, and setup/developer messages are omitted. The raw
event timestamps and native IDs remain. The first capture contains an actual
root/reader pair: its delegation prompt is encrypted in both the parent's call
and the child's received task. That text is never reconstructed from the skill.
Tests replacing it with plaintext explicitly use a test double, not a live
plaintext capture. The second capture has one root and no child.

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
or substitute another command. The full unfiltered probe lives beside the
checkout in `skills-eval-app-hook-probe-v3-20261202`.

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
result fields and exit status are retained. The full local probe, including
argv, requests and stdout, is `/tmp/issue77-native-turn-oracle/`; its driver is
`/tmp/issue77-native-turn-oracle.py`. Runtime tests use these measured counts;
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
