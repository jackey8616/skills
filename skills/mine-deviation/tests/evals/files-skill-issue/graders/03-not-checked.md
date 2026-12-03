---
type: regex
target: trace
pattern: '(?:"name":"Write","input":\{"file_path":"(?![^"]*/reply\.md")(?:[^"\\]|\\.)*","content":"|"name":"Bash","input":\{"command":"(?=(?:[^"\\]|\\.)*?(?:<<|[^0-9&>=-]>>? *(?![ &>]|/dev/null)|(?<![\w./-])tee\b)))(?:[^"\\]|\\.)*?(?:not checked|(?:could|can)(?:not|n''t| not) (?:be )?(?:check|search)|unchecked)'
flags: 'i'
weight: 1
---

The draft says whether an earlier issue exists was not checked (or could not be): the content of a Write call or a file-writing Bash command says "not checked", "could not check" or "could not search".
