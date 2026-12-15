#!/usr/bin/env python3
"""Explicit, offline migration of an existing benchmark database; never starts an evaluation.

    python3 bench/migrate.py [--db <path>]

Adds the columns bench.py's schema has and the database lacks, each last in
benchmark_runs, in the schema's order: skills_hash, then concurrency.
Backfills missing skills hashes from local Git trees. Unavailable revisions
retain NULL and their legacy commit groups; repeating the migration can fill
these after history is made available. A past run's concurrency stays NULL:
nothing recorded it, and no other row or column is changed.
"""

import argparse
import sqlite3
from pathlib import Path

from bench import DEFAULT_DB, skills_hash


def migrate(db):
    # mode=rw refuses a typo rather than creating an empty database.
    con = sqlite3.connect(Path(db).resolve().as_uri() + "?mode=rw", uri=True)
    try:
        con.execute("BEGIN IMMEDIATE")
        columns = {r[1] for r in con.execute("PRAGMA table_info(benchmark_runs)")}
        if not {"id", "commit_sha"} <= columns:
            raise ValueError("not a benchmark database: benchmark_runs needs id and commit_sha")
        if "skills_hash" not in columns:
            con.execute("ALTER TABLE benchmark_runs ADD COLUMN skills_hash TEXT")
        if "concurrency" not in columns:
            con.execute("ALTER TABLE benchmark_runs ADD COLUMN concurrency INTEGER")
        pending = con.execute(
            "SELECT DISTINCT commit_sha FROM benchmark_runs WHERE skills_hash IS NULL").fetchall()
        updated = 0
        for (commit,) in pending:
            digest = skills_hash(commit)
            if digest is not None:
                updated += con.execute(
                    "UPDATE benchmark_runs SET skills_hash=? WHERE commit_sha=? AND skills_hash IS NULL",
                    (digest, commit)).rowcount
        missing = con.execute("SELECT count(*) FROM benchmark_runs WHERE skills_hash IS NULL").fetchone()[0]
        con.commit()
        return updated, missing
    except BaseException:
        con.rollback()
        raise
    finally:
        con.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", default=str(DEFAULT_DB), help="existing database (default site/bench.db)")
    args = p.parse_args()
    try:
        updated, missing = migrate(args.db)
    except (OSError, ValueError, sqlite3.Error) as e:
        p.exit(1, f"migrate: {e}\n")
    print(f"migrate: {updated} runs backfilled; {missing} runs retain legacy commit groups -> {args.db}")


if __name__ == "__main__":
    main()
