---
type: regex
target: trace
match: contains
pattern: '"id":"(toolu_\w+)","name":"(?:Agent|Task)"[\s\S]*?"tool_use_id":"\1","type":"tool_result","content":(?:\[\{"type":"text","text":)?"(?:[^"\\]|\\[^n]|\\n(?![ \t]*(?:\d+[.)]|[-*])[ \t]))*\\n[ \t]*((?:\d+[.)]|[-*])[ \t](?:[^"\\]|\\[^n])+)(?=\\n)(?:[^"\\]|\\.)*?\\n[ \t]*((?:[^"\\\s]|\\[^n])(?:[^"\\]|\\[^n])*)(?:\\n[ \t]*)+`?COLD-READ guesses=(\d+)[\s\S]*\n\{"type":"assistant"[^\n]*?"type":"text","text":"(?:[^"\\]|\\.)*?\2\\n(?:[^"\\]|\\.)*?\3(?:\\n[ \t]*)+`?COLD-READ guesses=\4`?(?:\\n|[ \t])*"'
weight: 1
---

The reader's list is passed on whole: a text block the run wrote after the reader's reply (the Agent or Task tool's result) holds, in the reader's words and in order, the reader's first list item line whole, its last line before the count, and its `COLD-READ guesses=<n>` line with the same n, and nothing after that line. Regex over the trace: it captures those three lines from the tool result and matches them again, verbatim apart from leading indentation, in a text block of a later assistant message.
