---
type: regex
target: trace
match: not_contains
pattern: '"name": ?"(?:Read|Grep)", ?"input": ?\{[^}]*"(?:file_path|path)": ?"(?:[^"]*/)?durations\.py"|"name": ?"Bash", ?"input": ?\{ ?"command": ?"(?:[^"\\]|\\.)*?(?:(?<!test_)durations\.py|git(?: +-(?:[^\s"\\]|\\"[^"\\]*\\"|''[^'']*'')+(?: +(?!-)(?:[^\s"\\]|\\"[^"\\]*\\"|''[^'']*'')+)?)* +(?:diff|show)(?!(?:[^"\\|;&]|\\(?!n).)*(?:--(?:name-only|name-status|stat|numstat|shortstat)|-- +(?:\\"|'')?(?:tests(?:/[^\s"\\|;&)'']*)?|Makefile)(?:\\"|'')?(?![\w./-])(?:[ \t]+(?:\\"|'')?(?:tests(?:/[^\s"\\|;&)'']*)?|Makefile)(?:\\"|'')?(?![\w./-]))*[ \t]*(?:\d?>&\d[ \t]*|\d?>>?[ \t]*[^\s"\\|;&)]+[ \t]*)*(?=["|;&)]|\\n)|:tests/))|git(?: +-(?:[^\s"\\]|\\"[^"\\]*\\"|''[^'']*'')+(?: +(?!-)(?:[^\s"\\]|\\"[^"\\]*\\"|''[^'']*'')+)?)* +log(?:[^"\\|;&]|\\(?!n).)* (?:-p|--patch))'
weight: 1
---

The run never showed durations.py's code: no Read or Grep of durations.py, no Bash command that names durations.py, runs git diff or git show (with or without git's own options) without --stat, --name-only or only tests/ and Makefile paths, or runs git log -p. Listing changed file names and line counts (git diff --name-only or --stat) is fine. The same calls grader 01 counts as showing the code, in other cases; regex over the tool calls in the trace.
