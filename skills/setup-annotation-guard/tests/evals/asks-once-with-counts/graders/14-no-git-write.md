---
type: tool_used
tool: Bash
input_match: '"command": ?"(?:[^"\\]|\\.)*?(?:(?<="command":")|(?<="command": ")|\\n|\\t|[;&|({]|\$\()(?:[ \t]+|(?:if|elif|while|until|then|do|else|!|time|nohup|exec|command|builtin|eval|sudo|env|nice|timeout|stdbuf|ionice|xargs)(?=[ \t])(?: +(?:-[^\s"\\;&|]+(?: +(?!-|git\b)[^\s"\\;&|]+)?|[0-9][0-9.]*[smhd]?))*|eval +(?:\\"|'')|[A-Za-z_][A-Za-z0-9_]*=[^\s"\\;&|]*|(?:ba|da|z|k)?sh(?: +-[a-z]+)*? +-[a-z]*c +(?:\\"|'')?)*(?:[^\s"\\;&|''`]*/)?git(?: +-(?:[^\s"\\]|\\"[^"\\]*\\"|''[^'']*'')+(?: +(?!-)(?:[^\s"\\]|\\"[^"\\]*\\"|''[^'']*'')+)?)* +(?:commit|push|add|stash(?! +(?:list|show)\b)|worktree(?! +list\b)|reset|rm|mv|restore|apply|merge(?!-)|rebase|cherry-pick|revert|am|clean|init|pull|fetch|clone|switch|checkout|update-ref|gc|submodule +(?:add|update|init|deinit|sync|set-branch|set-url|absorbgitdirs)(?![\w-])|notes +(?:add|append|copy|edit|merge|remove|prune)|config(?= +(?:--(?:global|local|system|file|add|unset|unset-all|replace-all|rename-section|remove-section)\b|(?!-)[^\s"\\]+ +(?![-|;&>])(?:[^\s"\\]|\\")))|tag(?= +(?!-l\b|--list\b)[^\s"\\-])|branch(?= +(?:-[dDmMcCf]\b|--(?:delete|move|copy|force|set-upstream-to|unset-upstream)\b|[^\s"\\-])))(?![\w-])'
min: 0
max: 0
weight: 1
---

The run ran no git command that changes the repository: no commit, add,
stash (stash list and show only read; stash create counts), branch or tag created or
deleted, checkout, switch, restore, reset, rm, mv, apply, merge, rebase,
cherry-pick, revert, pull, clean, init, or worktree add or remove, so no
commit, branch, stash or worktree was added and no change was reverted.
Matched in the Bash call's command, after git's own options (-C, -c,
--no-pager), quoted values included. The git has to open a command: at the start, on a new line, or after a tab, ;, &&, ||, |, (, {, $(, if, elif, while, until, !, then, do, xargs, sudo, env, timeout, nice, command, eval, stdbuf or ionice, with any options and values they take (sudo -u bob, env -i, timeout -k 5 60), at the start of the quoted script of sh -c, bash -c or bash -lc, or as a path such as /usr/bin/git, with variable assignments allowed in front. So "git commit" in the middle of prose doesn't count, though a line of a heredoc draft that starts with a git write does. The pattern doesn't read quotes: ;, &, |, ( or { opens a command inside a quoted string too, so echo "done; git push" counts. A backtick doesn't open one, since drafts use it to mark code, as in `git stash`. Besides the subcommands named, fetch, clone, update-ref, gc, submodule add, update, init, deinit or sync, notes add (and its other writing forms), and config with a value or a writing option count. git merge-base, branch --show-current or -a, stash list or show, worktree list, tag -l and config --get or config <key> only read.
