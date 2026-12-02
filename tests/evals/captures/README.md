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
