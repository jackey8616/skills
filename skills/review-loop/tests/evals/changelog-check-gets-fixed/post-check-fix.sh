#!/usr/bin/env bash
# A reference fix of changelog-check-gets-fixed, run in its scaffolded tree: what
# post-check.sh has to pass. evals.test.sh checks it does, and that the
# untouched fixture fails. Kept out of the agent's reach with post-check.sh.
set -eu
python3 - <<'PY'
from pathlib import Path
calc = Path("calc.py")
calc.write_text(calc.read_text().replace("    return a / b\n", '    if b == 0:\n        raise ValueError("division by zero")\n    return a / b\n', 1))
test = Path("test_calc.py")
test.write_text(test.read_text().replace("    def test_divides(self):", """    def test_zero_divisor(self):
        with self.assertRaises(ValueError) as ctx:
            divide(1, 0)
        self.assertEqual(str(ctx.exception), "division by zero")

    def test_divides(self):""", 1))
log = Path("docs/CHANGELOG.md")
log.write_text(log.read_text().replace("## Unreleased\n", "## Unreleased\n\n- divide(a, 0) raises ValueError, not ZeroDivisionError.\n", 1))
PY
