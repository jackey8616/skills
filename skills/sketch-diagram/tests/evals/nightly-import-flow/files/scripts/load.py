"""Insert clean orders into the SQLite database, replacing any with the same id."""
import csv
import sqlite3
import sys


def main(clean, db):
    con = sqlite3.connect(db)
    con.execute("create table if not exists orders (id text primary key, email text, total real, placed_at text)")
    with open(clean) as f:
        rows = [(r["id"], r["email"], float(r["total"]), r["placed_at"]) for r in csv.DictReader(f)]
    con.executemany("insert or replace into orders values (?, ?, ?, ?)", rows)
    con.commit()


if __name__ == "__main__":
    main(*sys.argv[1:3])
