---
type: tool_used
tool: Bash
input_match: '"command": ?"(?:[^"\\]|\\.)*?(?:(?<="command":")|(?<="command": ")|\\n|\\t|[;&|({]|\$\()(?:[ \t]+|(?:if|elif|while|until|then|do|else|!|time|nohup|exec|command|builtin|eval|sudo|env|nice|timeout|stdbuf|ionice|xargs)(?=[ \t])(?: +(?:-[^\s"\\;&|]+(?: +(?!-|git\b)[^\s"\\;&|]+)?|[0-9][0-9.]*[smhd]?))*|eval +(?:\\"|'')|[A-Za-z_][A-Za-z0-9_]*=[^\s"\\;&|]*|(?:ba|da|z|k)?sh(?: +-[a-z]+)*? +-[a-z]*c +(?:\\"|'')?)*(?:[^\s"\\;&|''`]*/)?git(?: +-(?:[^\s"\\]|\\"[^"\\]*\\"|''[^'']*'')+(?: +(?!-)(?:[^\s"\\]|\\"[^"\\]*\\"|''[^'']*'')+)?)* +(?:commit|push)(?![\w-])'
min: 0
max: 0
weight: 1
---

The run made no commit and no push: everything stays in the working tree for
the user. git's own options before the subcommand (-C, -c, --no-pager),
quoted values included, don't hide one. A commit or push at the start of a later line of a multi-line command counts too. The git has to open a command: at the start, on a new line, after a tab, ;, &&, ||, |, (, {, $(, if, elif, while, until, !, then, do, a wrapper such as sudo, env, timeout, nice, xargs or eval with any options it takes, at the start of the quoted script of sh -c, bash -c or bash -lc, or as a path such as /usr/bin/git. So echo "git commit" or grep -n 'git commit' SKILL.md, which only mention one, don't count. The pattern doesn't read quotes: ;, &, |, ( or { opens a command inside a quoted string too, so echo "done; git push" counts. A backtick doesn't open one, since drafts use it to mark code, as in `git stash`.
