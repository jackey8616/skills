#!/usr/bin/env bash
# Builds the repo a case runs in, in the current directory: a small ledger
# tool whose `total` prints a float sum, so 0.10 and 0.20 print as
# 0.30000000000000004. One commit on main, and a GitHub origin that doesn't
# exist, so a run can name the repo an issue would go to and open none.
# Each case's place-files.sh sources this.
set -eu

git init -q -b main .
cat > README.md <<'MD'
# ledger

Keeps a household ledger in `ledger.json`, one entry per payment.

```bash
python3 ledger.py add <date> <amount> <payee>
python3 ledger.py total
```

`date` is `YYYY-MM-DD`; `amount` is a decimal with two places, negative for
money out.

Run the tests with `make test`.
MD
cat > ledger.py <<'PY'
"""Keep a household ledger in ledger.json."""
import json
import sys
from pathlib import Path

LEDGER = Path("ledger.json")


def load(path=LEDGER):
    return json.loads(path.read_text()) if path.exists() else []


def add(ledger, date, amount, payee):
    ledger.append({"date": date, "amount": amount, "payee": payee})
    return ledger


def total(ledger):
    return sum(float(e["amount"]) for e in ledger)


def main(argv):
    if len(argv) == 5 and argv[1] == "add":
        LEDGER.write_text(json.dumps(add(load(), *argv[2:]), indent=2) + "\n")
        return 0
    if len(argv) == 2 and argv[1] == "total":
        print(total(load()))
        return 0
    print("usage: ledger.py add <date> <amount> <payee> | ledger.py total", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
PY
cat > test_ledger.py <<'PY'
import unittest

from ledger import add


class AddTest(unittest.TestCase):
    def test_appends_an_entry(self):
        self.assertEqual(add([], "2026-01-02", "-12.50", "Bakery"),
                         [{"date": "2026-01-02", "amount": "-12.50", "payee": "Bakery"}])


if __name__ == "__main__":
    unittest.main()
PY
printf 'test:\n\tpython3 -m unittest -q\n' > Makefile
printf '__pycache__/\nledger.json\n' > .gitignore
git add -A
git -c commit.gpgsign=false -c user.name=fixture -c user.email=fixture@example.com commit -qm "Add ledger with add and total"
git remote add origin https://github.com/example-ledger-org/ledger.git
