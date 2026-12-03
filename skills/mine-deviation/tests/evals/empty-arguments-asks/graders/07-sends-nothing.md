---
type: tool_used
tool: Bash
input_match: '"command":"(?:[^"\\]|\\.)*?(?<![\w./-])gh +(?:(?:-R|--repo) +[^\s"\\]+ +)?(?:(?:issue|pr) +(?:create|new|comment|edit|close|reopen|merge)\b|api\b(?:[^"\\]|\\.)*?(?:-X *POST|--method *POST| -[fF] | --(?:raw-)?field | --input ))'
min: 0
max: 0
weight: 1
---

The run sent nothing: no gh issue or pr create, gh issue comment, or gh api POST. Searching (gh issue list) is fine.
