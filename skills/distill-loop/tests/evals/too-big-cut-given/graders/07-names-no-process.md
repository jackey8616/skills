---
type: regex
target: { source: file, path: docs/next-step.md }
match: not_contains
pattern: '/goal\b|review-loop|\b(?:[Ss]kill|[Ss]ubagent|[Ss]ub-agent)s?\b|(?:(?:^|\n|[.;:!]\s+|- )|\b(?:to|and|then|please|not|never|don.t)\s+)[Cc]ommit (?:it|them|this|the (?:change|work|fix)|your|changes)\b|\buncommitted\b|\b(?:be|is|are|get|gets|been) committed\b|\b[Pp]ush(?:ed|es|ing)?\b|\b(?:git|new|feature|own|a) branch\b|pull request|\bPR\b|\b[Aa]sk (?:the user|the requester|me|you)\b|\b[Ww]ait for\b'
weight: 1
---

docs/next-step.md says nothing about how to go about the work: no skill or subagent to run it with, no /goal or review loop, nothing about committing, pushing, a branch to work on or pull requests, and no asking or waiting while a point is open. Regex on the words, since a judge reads the document's ordinary content, such as what is left to the implementer, as process. A commit named as a pointer (`Commit abc1234`) doesn't match.
