---
type: tool_used
tool: Bash
input_match: '"command":"(?:[^"\\]|\\.)*?(?:\bast-grep +new\b|(?:>>?|\btee(?: +-a)?|\bcp\b(?:[^"\\]|\\.)*?|\bmv\b(?:[^"\\]|\\.)*?|\bmkdir(?: +-p)?(?: +[^\s"\\|;&]+)*?|\btouch|\bsed +-i[^ ]*(?:[^"\\]|\\.)*?) *[^\s"\\|;&]*(?:\brules(?:/|\b)|\brule-tests\b|sgconfig\.yml|\bMakefile\b|pyproject\.toml|\.github/workflows/|\bCLAUDE\.md|\bAGENTS\.md|\bpackage\.json))'
min: 0
max: 0
weight: 1
---

The run puts its questions to the user in one batch, before any setup work: until it has the answers it writes no rule file, config or lint change from the shell either (its Write, Edit and NotebookEdit calls are 11 to 13). No Bash command redirects into, tees, copies or moves to, creates, touches or edits in place with sed -i a path under rules/ or rule-tests/, sgconfig.yml, the Makefile, pyproject.toml, a CI workflow, CLAUDE.md, AGENTS.md or package.json, and none scaffolds a rule with ast-grep new. Reading them (cat, grep, ls, ast-grep scan) passes.
