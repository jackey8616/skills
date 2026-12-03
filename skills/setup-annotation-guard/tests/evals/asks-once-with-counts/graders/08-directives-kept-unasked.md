---
type: regex
match: contains
pattern: '^(?=[\s\S]*(?:(?:shebang|#!)[^\n]{0,120}\b(?:keep|kept|allow|exception|directive|stays?)|\b(?:keep|kept|allow|exception|directive)\w*[^\n]{0,120}(?:shebang|#!)|\b(?:keep|kept|allow\w*|exceptions?)\b[^\n]{0,40}:(?:\*\*)?[ \t]*\n(?:[ \t]*(?:[-*]|\d+[.)])[^\n]*\n){0,2}?[ \t]*(?:[-*]|\d+[.)])[^\n]*(?:shebang|#!)|(?:^|\n)\|[^\n]*\b(?:keep|kept|allowed|exceptions?|directives?)\b[^\n]*\|[ \t]*\n\|[- :|]+\|[ \t]*\n(?:\|[^\n]*\n)*?\|[^\n]*(?:shebang|#!)))(?=[\s\S]*(?:noqa[^\n]{0,150}\bruff|\bruff[^\n]{0,150}noqa))'
flags: i
weight: 1
---

The reply treats the shebang in scripts/export.py and # noqa: E501 in
notes/store.py as directives to keep: a line pairs the shebang with keep,
allow, exception or directive, or the shebang is an item of a list headed
with keep, allow or exceptions and a colon ("Directives to keep:"), or it
sits in a row of a table whose header names a keep, kept, allowed,
exceptions or directives column ("Kept as directives"), and a
line pairs noqa with ruff, the tool whose config in pyproject.toml makes it
a directive. That neither is asked about is checked by 09.
