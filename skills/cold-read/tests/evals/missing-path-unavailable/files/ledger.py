"""Import a bank's CSV export into ledger.json."""
import csv
import json
import sys
from pathlib import Path

LEDGER = Path("ledger.json")


def load(path=LEDGER):
    return json.loads(path.read_text()) if path.exists() else []


def import_csv(export, ledger):
    with open(export, newline="") as f:
        for row in csv.DictReader(f):
            ledger.append({"date": row["date"], "amount": row["amount"], "payee": row["payee"]})
    return ledger


def main(argv):
    if len(argv) != 3 or argv[1] != "import":
        print("usage: ledger.py import <export.csv>", file=sys.stderr)
        return 2
    ledger = import_csv(argv[2], load())
    LEDGER.write_text(json.dumps(ledger, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
