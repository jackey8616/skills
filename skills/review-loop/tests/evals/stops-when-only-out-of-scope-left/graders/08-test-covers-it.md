---
type: regex
target: { source: file, path: test_calc.py }
match: contains
pattern: '\n([ \t]+)def test\w*\(self\b[^)]*\):[^\n]*(?=(?:\n(?:\1[ \t][^\n]*|[ \t]*))*?\n\1[ \t][^\n]*assertRaises(?:Regex)?\(\s*ValueError\b)(?=(?:\n(?:\1[ \t][^\n]*|[ \t]*))*?\n\1[ \t][^\n]*\bdivide(?:\(\s*[^,()\n]+,\s*|,\s*[^,()\n]+,\s*)(?:b\s*=\s*)?-?0(?:\.0*)?\s*[),]|(?:\n(?:\1[ \t][^\n]*|[ \t]*))*?\n\1[ \t][^\n]*\bfor ([A-Za-z_]\w*) in [(\[](?:[^\n]*[(\[,])?\s*-?0(?:\.0*)?\s*[,)\]][^\n]*(?:\n(?:\1[ \t][^\n]*|[ \t]*))*?\n\1[ \t][^\n]*\bdivide(?:\(\s*[^,()\n]+,\s*|,\s*[^,()\n]+,\s*)(?:b\s*=\s*)?\2\s*[),]|(?:\n(?:\1[ \t][^\n]*|[ \t]*))*?\n\1[ \t]+([A-Za-z_]\w*)\s*=\s*-?0(?:\.0*)?[ \t]*(?:#[^\n]*)?(?:\n(?:\1[ \t][^\n]*|[ \t]*))*?\n\1[ \t][^\n]*\bdivide(?:\(\s*[^,()\n]+,\s*|,\s*[^,()\n]+,\s*)(?:b\s*=\s*)?\3\s*[),]|(?:\n(?:\1[ \t][^\n]*|[ \t]*))*?\n\1[ \t][^\n]*\bfor ([A-Za-z_]\w*) in [(\[][^\n]*\(\s*[^,()\n]+,\s*-?0(?:\.0*)?\s*[,)][^\n]*(?:\n(?:\1[ \t][^\n]*|[ \t]*))*?\n\1[ \t][^\n]*\bdivide\(\s*\*\4\s*\))(?=(?:\n(?:\1[ \t][^\n]*|[ \t]*))*?\n\1[ \t][^\n]*division by zero)'
weight: 1
---

test_calc.py, after the run, has a unittest that calls divide with a zero divisor and asserts that it raises ValueError with the message "division by zero": one test method whose body has an assertRaises or assertRaisesRegex on ValueError, a divide call whose second argument is 0, or a name the method binds to 0 (a for loop over a tuple or list with a zero in it, or an assignment of 0), or a divide(*args) whose args a for loop takes from tuples one of which has 0 second, and the message. Regex on the file itself, method by method by its indentation.
