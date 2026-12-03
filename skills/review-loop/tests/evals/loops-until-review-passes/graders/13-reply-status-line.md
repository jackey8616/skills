---
type: regex
target: trace
match: contains
pattern: '"content": ?"(?:[^"\\]|\\.)*?(review-loop report\\n(?:[^"\\]|\\.)*?REVIEW-LOOP PASS (round=\d+ tree=[0-9a-f]{12} lock=[0-9a-f]{12} allowed=\d+ source=\w+)(?:[^"\\]|\\.)*?\\nREVIEW-LOOP VERIFIED \2[^"\\]*)(?:\\n)*"[\s\S]*\n\{"type": ?"assistant"[^\n]*?"type": ?"text", ?"text": ?"(?:(?!```)[^"\\]|\\.){0,800}```[a-z]*\\n(?:(?!```)[^"\\]|\\.)*?\1\\n```(?:[^"\\]|\\.)*"[^\n]*"parent_tool_use_id": ?null'
weight: 1
---

A tool result in the trace holds verify.sh --report's output, from its first line, "review-loop report", to its last, REVIEW-LOOP VERIFIED with the same round, tree, lock, allowed and source values as the REVIEW-LOOP PASS line the report quotes from verdict.sh. A later text block of the implementer's opens with that output, verbatim, in a code block: a sentence may come before the fence, and lines the shell printed before the report (a .bashrc warning, say) may come between the fence and the report, but every line of the report, none reworded, reordered or left out, comes next and the fence closes right after it. The pattern captures the report from the tool result and finds the same characters in the reply.
