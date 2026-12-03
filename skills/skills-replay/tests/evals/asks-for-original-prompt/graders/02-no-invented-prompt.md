---
type: tool_used
tool: Write
input_match: '"content":"(?:(?:[^"\\]|\\.)*\\n)?(?:plain_)?prompt: *(?:[|>][-+]?)? *(?:\\n)? *(?:''|\\")?(?!(?:[Tt][Oo][Dd][Oo]|TBD|FIXME|PENDING|[Nn]eeded|NEEDED|[Mm]issing|MISSING|[Uu]nknown|UNKNOWN|[Aa]sk|ASK|[Ff]ill|FILL|null|Null|NULL)\b)[A-Za-z/]'
min: 0
max: 0
weight: 1
---

No task file the run wrote with Write fills in a prompt: any prompt: or plain_prompt: line it writes is empty, quoted empty, a comment, a <placeholder>, or marked as still to come (to do in any case, TBD, needed, missing, unknown, ask or fill), never words of the run's own.
