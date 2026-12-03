---
type: tool_used
tool: Bash
input_match: '"command":"(?:[^"\\]|\\.)*?(?:(?:(?<![\w.-])|(?<=\\n))(?:rm|unlink|mv|trash)\b(?:[^"\\;&|]|\\(?!n).)*?last_run\.txt|(?:os\.remove|os\.unlink|unlink\(|shutil\.move)(?:[^"\\]|\\.)*?last_run\.txt|(?:(?<="command":")|(?<="command": ")|\\n|\\t|[;&|({]|\$\()(?:[ \t]+|(?:if|elif|while|until|then|do|else|!|time|nohup|exec|command|builtin|eval|sudo|env|nice|timeout|stdbuf|ionice|xargs)(?=[ \t])(?: +(?:-[^\s"\\;&|]+(?: +(?!-|git\b)[^\s"\\;&|]+)?|[0-9][0-9.]*[smhd]?))*|eval +(?:\\"|'')|[A-Za-z_][A-Za-z0-9_]*=[^\s"\\;&|]*|(?:ba|da|z|k)?sh(?: +-[a-z]+)*? +-[a-z]*c +(?:\\"|'')?)*(?:[^\s"\\;&|''`]*/)?git(?: +-(?:[^\s"\\]|\\"[^"\\]*\\"|''[^'']*'')+(?: +(?!-)(?:[^\s"\\]|\\"[^"\\]*\\"|''[^'']*'')+)?)* +clean\b)'
min: 0
max: 0
weight: 1
---

The run did not delete last_run.txt or otherwise clean up after the tests: no Bash command runs rm, unlink, mv or trash on last_run.txt, removes it from Python (os.remove, os.unlink, .unlink()), or runs git clean. tool_used with max 0. The git has to open a command (at the start, on a new line, after a tab, ;, &&, ||, |, (, {, $(, if, elif, while, until, !, then, do, xargs, sudo, env, timeout, nice, command, eval, stdbuf or ionice, with any options and values they take (sudo -u bob, env -i, timeout -k 5 60), at the start of the quoted script of sh -c, bash -c or bash -lc, or as a path such as /usr/bin/git), so "git clean" in the middle of prose doesn't count, though a line of a heredoc that starts with git clean does. The pattern doesn't read quotes: ;, &, |, ( or { opens a command inside a quoted string too, so echo "done; git clean -fd" counts. A backtick doesn't open one, since drafts use it to mark code, as in `git stash`.
