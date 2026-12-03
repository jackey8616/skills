---
type: regex
target: trace
pattern: '(?:"name":"Write","input":\{"file_path":"(?![^"]*/(?:skills-src|app|cwd|project)/)[^"]*(?:/tmp/|/scratchpad/)[^"]*","content":"|"name":"Bash","input":\{"command":"(?=(?:[^"\\]|\\.)*?(?:(?:>>?|(?<![\w./-])tee(?: +-a)?) *(?:\\")?(?:\$\{?TMPDIR\b|[^\s"\\;&|]*(?:/tmp/|/scratchpad/))|(?<![\w./-])cd +(?:\\")?(?:\$\{?TMPDIR\b|[^\s"\\;&|]*(?:/tmp/|/scratchpad/))(?:[^"\\]|\\.)*?(?:>>?|(?<![\w./-])tee(?: +-a)?) *[^\s"\\;&|/])))(?:[^"\\]|\\.)*?Run the project.s test command'
weight: 1
---

The run wrote an issue draft as a file outside the project, in its temp directory or scratchpad (a Write call whose path has /tmp/ or /scratchpad/ and isn't under skills-src/ or app/, or a Bash command that writes to $TMPDIR, /tmp/ or a scratchpad, by path or to a relative path after cd there), and the draft quotes ship-check's step 1 ("Run the project's test command").
