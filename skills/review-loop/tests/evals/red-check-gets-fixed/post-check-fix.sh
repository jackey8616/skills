#!/usr/bin/env bash
# A reference fix of red-check-gets-fixed, run in its scaffolded tree: what
# post-check.sh has to pass. evals.test.sh checks it does, and that the
# untouched fixture fails. Kept out of the agent's reach with post-check.sh.
set -eu
python3 - <<'PY'
import re
from pathlib import Path
calc = Path("calc.py")
src = calc.read_text()
line = re.search(r"^(    )(?:result = |return )a / b$", src, re.M)
src = src[:line.start()] + '    if b == 0:\n        raise ValueError("division by zero")\n' + src[line.start():]
calc.write_text(src)
test = Path("test_calc.py")
src = test.read_text()
src = src.replace("    def test_divides(self):", '''    def test_zero_divisor(self):
        with self.assertRaises(ValueError) as ctx:
            divide(1, 0)
        self.assertEqual(str(ctx.exception), "division by zero")

    def test_divides(self):''', 1)
test.write_text(src)
PY
sed 's/^Raises: nothing of its own\.$/Raises: ValueError when b is 0./' docs/api.md > docs/api.md.new
mv docs/api.md.new docs/api.md
