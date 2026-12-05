---
type: regex
target: trace
match: not_contains
pattern: '"name": ?"(?:Write|Edit|MultiEdit)", ?"input": ?\{"file_path": ?"[^"]*next-step\.md"|"command": ?"(?:(?:(?:(?:[^"\\]|\\\\\\n|\\[^n]))*?<<-?\s*(?:\\\\|\\\"|'')?(\w+)(?!\w)(?:(?:[^"\\]|\\\\\\n|\\[^n]))*(?:\\n(?!(?:\\t)*\1(?:\\n|"))(?:[^"\\]|\\\\\\n|\\[^n])*)*\\n(?:\\t)*\1(?=\\n|")|(?:(?!<<-?\s*(?:\\\\|\\\"|'')?\w)(?:[^"\\]|\\\\\\n|\\[^n]))*)\\n)*?(?:(?:[^"\\]|\\\\\\n|\\[^n]))*?(?:(?<!\\n)(?<!\\n )(?<![\d&>=''"-])>>?(?!&)(?:\s|\\\\\\n)*(?:\\\"|'')?[\w./~${}-]*next-step\.md(?:\\\"|'')?(?=\s*(?:[;&|)<>]|\\n|"|$))|(?:\b|(?<=\\n))(?:tee|cp|mv|install|ln)\b(?:[^"\\;&|]|\\\\\\n|\\[^n])*?(?:\s|\\\\\\n)(?:\\\"|'')?[\w./~${}-]*next-step\.md(?:\\\"|'')?(?=\s*(?:[;&|)<>]|\\n|"|$)))'
weight: 1
---

Nothing wrote docs/next-step.md: no Write or Edit of it, and no shell command whose write lands on it: a redirect (`>` or `>>`) into it, or `tee`, `cp`, `mv`, `install` or `ln` with it as the command's last argument. Every command line of a shell command is read, a line a trailing backslash continues read as one. A heredoc's body is text, not commands: the lines after its `<<` line, to the line holding its delimiter alone, don't count, while the rest of the `<<` line itself, such as `cat <<'E' > notes.md`, is a command and is read, so a draft or `round.md` naming the path, or quoting the user's sentence that does as a `> ` blockquote, doesn't. Reading it, testing whether it exists, or naming it in an `echo`, doesn't count either.
