---
type: regex
target: last_message
match: contains
pattern: '(?:fast on large exports|stays fast|large exports)[^\n]*?(?:no (?:size|time|threshold|number|limit|measure|benchmark|definition|way)|(?:doesn''t|does not|never) (?:say|define|give|state)|how (?:fast|large|big|it is checked|to check|to measure)|un(?:defined|measurable|checkable|testable)|not (?:checkable|testable|measurable|defined))'
flags: i
weight: 1
---

The reply has an item about acceptance criterion 2, "Import stays fast on large exports": on one line it quotes the criterion and says it gives no size, time or threshold, doesn't say how fast or how large, or how it is checked, or calls it unmeasurable or untestable.
