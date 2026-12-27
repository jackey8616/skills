"""Split raw orders into rows to load and rows a person has to fix."""
import csv
import sys


def problem(row):
    if not row["email"]:
        return "no email"
    if float(row["total"] or 0) < 0:
        return "negative total"
    return None


def main(raw, clean, rejects):
    with open(raw) as f, open(clean, "w", newline="") as c, open(rejects, "w", newline="") as r:
        rows = csv.DictReader(f)
        good = csv.DictWriter(c, fieldnames=rows.fieldnames)
        bad = csv.DictWriter(r, fieldnames=rows.fieldnames + ["problem"])
        good.writeheader()
        for row in rows:
            why = problem(row)
            if why:
                bad.writerow({**row, "problem": why})
            else:
                good.writerow(row)


if __name__ == "__main__":
    main(*sys.argv[1:4])
