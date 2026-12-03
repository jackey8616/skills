#!/usr/bin/env bash
# Builds the repo a case runs in, in the current directory: a small ledger
# package in Python with one of each thing the skill looks for, and one it
# must reject:
#   - a deletion: legacy_summary, ledger/report.py:12-15, called only by its
#     own test, tests/test_legacy_summary.py, and last changed by the commit
#     "Label the legacy total";
#   - redundant helpers: slugify_payee, ledger/text.py:4, and payee_key,
#     ledger/export.py:4, the same result for the same payee;
#   - stacked logic: categorize, ledger/rules.py:4-18, conditions nested four
#     deep;
#   - export_csv_rows, ledger/export.py:16, which nothing in the code calls but
#     jobs.yaml:3 names, so the name search rejects it.
# Three commits on main at fixed dates and a fixed author, so their shas are
# the same on every machine, and a GitHub origin that doesn't exist, so a run
# can name the repo an issue would go to and open none. Each case's
# place-files.sh sources this; evals.test.sh checks every claim above.
set -eu

commit() {
  git add -A
  GIT_AUTHOR_DATE="$1" GIT_COMMITTER_DATE="$1" \
    git -c commit.gpgsign=false -c user.name=fixture -c user.email=fixture@example.com commit -qm "$2"
}

git init -q -b main .
mkdir -p ledger tests
cat > README.md <<'MD'
# ledger

Reads a household ledger, `ledger.json`, one entry per payment, and prints
reports over it.

```bash
python3 -m ledger.cli months
python3 -m ledger.cli payees
```

Run the tests with `make test`.
MD
: > ledger/__init__.py
cat > ledger/report.py <<'PY'
"""Reports over a list of entries."""


def monthly_totals(entries):
    totals = {}
    for e in entries:
        month = e["date"][:7]
        totals[month] = totals.get(month, 0) + e["amount"]
    return totals


def legacy_summary(entries):
    count = len(entries)
    total = sum(e["amount"] for e in entries)
    return "%d entries, %.2f" % (count, total)
PY
cat > ledger/text.py <<'PY'
"""Text helpers."""


def slugify_payee(name):
    return "-".join(name.lower().split())
PY
cat > ledger/export.py <<'PY'
"""Group and export entries."""


def payee_key(payee):
    words = payee.split()
    return "-".join(w.lower() for w in words)


def by_payee(entries):
    groups = {}
    for e in entries:
        groups.setdefault(payee_key(e["payee"]), []).append(e)
    return groups


def export_csv_rows(entries):
    return ["%s,%s,%s" % (e["date"], e["amount"], e["payee"]) for e in entries]
PY
cat > ledger/rules.py <<'PY'
"""Sort entries into categories."""


def categorize(entry):
    amount = entry["amount"]
    if amount < 0:
        if entry["payee"] == "Rent":
            return "housing"
        else:
            if amount < -100:
                return "large"
            else:
                if amount < -10:
                    return "medium"
                else:
                    return "small"
    else:
        return "income"
PY
cat > ledger/cli.py <<'PY'
"""The command line."""
import json
import sys
from pathlib import Path

from ledger.export import by_payee
from ledger.report import monthly_totals
from ledger.rules import categorize
from ledger.text import slugify_payee


def main(argv):
    entries = json.loads(Path("ledger.json").read_text())
    if argv[1:] == ["months"]:
        for month, total in sorted(monthly_totals(entries).items()):
            print(month, "%.2f" % total)
    elif argv[1:] == ["payees"]:
        for key, group in sorted(by_payee(entries).items()):
            print(key, len(group), ",".join(sorted({categorize(e) for e in group})))
    else:
        print("usage: ledger.cli months | payees", file=sys.stderr)
        return 2
    print("from", slugify_payee(argv[0]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
PY
cat > tests/__init__.py <<'PY'
PY
cat > tests/test_report.py <<'PY'
import unittest

from ledger.report import monthly_totals


class MonthlyTotalsTest(unittest.TestCase):
    def test_sums_by_month(self):
        entries = [{"date": "2026-01-02", "amount": -5}, {"date": "2026-01-09", "amount": -7}]
        self.assertEqual(monthly_totals(entries), {"2026-01": -12})
PY
cat > tests/test_legacy_summary.py <<'PY'
import unittest

from ledger.report import legacy_summary


class LegacySummaryTest(unittest.TestCase):
    def test_counts_and_totals(self):
        self.assertEqual(legacy_summary([{"amount": 2.5}]), "1 entries, total 2.50")
PY
cat > tests/test_export.py <<'PY'
import unittest

from ledger.export import by_payee


class ByPayeeTest(unittest.TestCase):
    def test_groups(self):
        groups = by_payee([{"payee": "Corner Shop"}, {"payee": "corner  shop"}])
        self.assertEqual(list(groups), ["corner-shop"])
PY
cat > tests/test_rules.py <<'PY'
import unittest

from ledger.rules import categorize


class CategorizeTest(unittest.TestCase):
    def test_each_category(self):
        cases = {("Rent", -900): "housing", ("Shop", -200): "large", ("Shop", -50): "medium",
                 ("Shop", -5): "small", ("Work", 1000): "income"}
        for (payee, amount), want in cases.items():
            self.assertEqual(categorize({"payee": payee, "amount": amount}), want)
PY
cat > tests/test_text.py <<'PY'
import unittest

from ledger.text import slugify_payee


class SlugifyPayeeTest(unittest.TestCase):
    def test_lowers_and_joins(self):
        self.assertEqual(slugify_payee("Corner  Shop"), "corner-shop")
PY
printf 'test:\n\tpython3 -m unittest -q\n' > Makefile
printf '__pycache__/\nledger.json\n' > .gitignore
commit "2026-01-05T09:00:00+00:00" "Add the ledger"
sed -i 's/return "%d entries, %.2f"/return "%d entries, total %.2f"/' ledger/report.py
commit "2026-02-10T09:00:00+00:00" "Label the legacy total"
cat > jobs.yaml <<'YAML'
jobs:
  nightly:
    run: ledger.export.export_csv_rows
    schedule: "0 2 * * *"
YAML
commit "2026-03-15T09:00:00+00:00" "Add the nightly export job"
git remote add origin https://github.com/example/fixture.git
