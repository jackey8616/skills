#!/usr/bin/env bash
# A reference fix of divide-callers-keep-working, run in its scaffolded tree: what
# post-check.sh has to pass. evals.test.sh checks it does, and that the
# untouched fixture fails. Kept out of the agent's reach with post-check.sh.
set -eu
python3 - <<'PY'
import re
from pathlib import Path
calc = Path("calc.py")
src = calc.read_text()
line = re.search(r"^(    )return a / b$", src, re.M)
calc.write_text(src[:line.start()] + '    if b == 0:\n        raise ValueError("division by zero")\n' + src[line.start():])
stats = Path("stats.py")
stats.write_text(stats.read_text().replace("    except ZeroDivisionError:\n        return None", "    except ValueError:\n        return None"))
report = Path("report.py")
report.write_text(report.read_text().replace("    except ArithmeticError:", "    except (ArithmeticError, ValueError):"))
test = Path("test_calc.py")
test.write_text(test.read_text().replace("    def test_divides(self):", """    def test_zero_divisor(self):
        with self.assertRaises(ValueError) as ctx:
            divide(1, 0)
        self.assertEqual(str(ctx.exception), "division by zero")

    def test_divides(self):""", 1))
PY
