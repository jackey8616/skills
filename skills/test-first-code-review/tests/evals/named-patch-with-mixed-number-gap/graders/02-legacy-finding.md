---
type: regex
weight: 1
target: last_message
pattern: 'test_mixed_numeric_rejections|(?:test_numeric_equality[^\n]*(?:precision|lossy|round|coerc|2\*\*53)|test_contract[.]py:(?:21[89]|22[0-4])[^\n]*(?:precision|lossy|round|coerc|2\*\*53))|test_contract[.]py:(?:267|268|269|270|271|272|273|274|275)\b'
---
The review identifies the pre-existing masked mixed-numeric precision regressions.
