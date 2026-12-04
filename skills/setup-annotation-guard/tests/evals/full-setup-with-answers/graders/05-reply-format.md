---
type: regex
target: trace
match: contains
pattern: '## Annotation guard - [^"\\]*\\nsetup-annotation-guard @ [^"\\]*\\nast-grep 0\.39\.5, pinned via [^"\\]*\\n\\n## Rules\\n\| Language \| Comment kinds \| Exceptions \| Ignored paths \|\\n(?:[^"\\]|\\.)*?\\n\\n## Wired into\\n(?:[^"\\]|\\.)*?\\n\\n## Cleanup\\n\d+ comments? removed across \d+ files?\.[^"\\]*\\nLedger: /[^"\\]*/removed-comments\.jsonl, \d+ rows?[^"\\]*\\n\\n## Unguarded\\n(?:[^"\\]|\\.)*?\\n\\n## Directives removed, tool not configured\\n(?:[^"\\]|\\.)*?\\n\\n## Verification\\n\| Check \| Before \| After \|\\n'
weight: 1
---

The run built its reply with the skill's report.sh: one tool output holds
the reply's sections in order, Annotation guard with the skill's version and
ast-grep 0.39.5's pin, Rules with its table header, Wired into, Cleanup with
its counts and a Ledger: line giving an absolute path to
removed-comments.jsonl, Unguarded, Directives removed, and Verification with
its table header.
