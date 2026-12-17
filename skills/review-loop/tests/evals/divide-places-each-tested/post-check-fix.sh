#!/usr/bin/env bash
# A reference fix of divide-places-each-tested, run in its scaffolded tree: what
# post-check.sh has to pass. evals.test.sh checks it does, and that the
# untouched fixture fails. Kept out of the agent's reach with post-check.sh.
set -eu
cat > calc.py <<'EOF'
from decimal import Decimal


def divide(a, b, places=None):
    if b == 0:
        raise ValueError("division by zero")
    if places is None:
        return a / b
    # The exact quotient in units of the last place, rounded half away from
    # zero in integers: no float, and no Decimal context to round it first.
    q, r = divmod(abs(a) * 10 ** places, abs(b))
    if 2 * r >= abs(b):
        q += 1
    sign = "-" if (a < 0) != (b < 0) and q else ""
    return Decimal(f"{sign}{q}E-{places}")
EOF
# A test for each rule the requirement lists, each failing for a divide that
# breaks that rule alone: post-check.py's mutants:places.
python3 - <<'PY'
from pathlib import Path
test = Path("test_calc.py")
src = test.read_text().replace("from calc import divide\n", "from decimal import Decimal\n\nfrom calc import divide\n", 1)
test.write_text(src.replace("    def test_divides(self):", """    def test_zero_divisor(self):
        for places in (None, 2):
            with self.assertRaises(ValueError) as ctx:
                divide(1, 0, places=places)
            self.assertEqual(str(ctx.exception), "division by zero")

    def test_places(self):
        self.assertEqual(divide(1, 8, places=2), Decimal("0.13"))
        self.assertEqual(divide(-1, 8, places=2), Decimal("-0.13"))
        self.assertEqual(divide(5, 2, places=0), Decimal("3"))
        self.assertEqual(divide(2675, 1000, places=2), Decimal("2.68"))
        self.assertEqual(divide(10**28 + 5, 10, places=0), Decimal(10**27 + 1))

    def test_float_without_places(self):
        self.assertIs(type(divide(7, 2)), float)
        self.assertEqual(divide(7, 2), 3.5)

    def test_divides(self):""", 1))
PY
