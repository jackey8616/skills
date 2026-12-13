#!/usr/bin/env python3
"""Explicit, offline schema migration; never starts an evaluation.

    python3 bench/migrate.py [--db <path>]

Adds skills_hash to the existing benchmark schema and backfills missing hashes
from local Git trees. Unavailable revisions retain NULL and their legacy commit
groups. Then adds complete_results.control and backfills it from the same
trees: whether each case is a control at its run's skills tree, as bench.py
records it for a new run (CONTROL_MARK). A row whose run has no skills tree
locally keeps NULL, which the dashboard reads as not a control. Repeating the
migration can fill these after history is made available.
"""

import argparse
import sqlite3
from pathlib import Path

from bench import DEFAULT_DB, control_case, skills_hash


def migrate(db):
    """Returns (runs whose skills_hash it filled, runs still without one,
    complete_results rows whose control it filled)."""
    # mode=rw refuses a typo rather than creating an empty database.
    con = sqlite3.connect(Path(db).resolve().as_uri() + "?mode=rw", uri=True)
    try:
        con.execute("BEGIN IMMEDIATE")
        columns = {r[1] for r in con.execute("PRAGMA table_info(benchmark_runs)")}
        if not {"id", "commit_sha"} <= columns:
            raise ValueError("not a benchmark database: benchmark_runs needs id and commit_sha")
        if "skills_hash" not in columns:
            con.execute("ALTER TABLE benchmark_runs ADD COLUMN skills_hash TEXT")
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
        controls = 0
        complete = {r[1] for r in con.execute("PRAGMA table_info(complete_results)")}
        if complete:
            if "control" not in complete:
                con.execute("ALTER TABLE complete_results ADD COLUMN control INTEGER")
            unmarked = con.execute(
                "SELECT DISTINCT b.skills_hash, c.skill, c.case_name FROM complete_results c"
                " JOIN benchmark_runs b ON b.id = c.benchmark_run_id"
                " WHERE c.control IS NULL AND b.skills_hash IS NOT NULL").fetchall()
            for tree, skill, case in unmarked:
                control = control_case(tree, skill, case)
                if control is not None:
                    controls += con.execute(
                        "UPDATE complete_results SET control=? WHERE control IS NULL AND skill=? AND case_name=?"
                        " AND benchmark_run_id IN (SELECT id FROM benchmark_runs WHERE skills_hash=?)",
                        (control, skill, case, tree)).rowcount
        con.commit()
        return updated, missing, controls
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
        updated, missing, controls = migrate(args.db)
    except (OSError, ValueError, sqlite3.Error) as e:
        p.exit(1, f"migrate: {e}\n")
    print(f"migrate: {updated} runs backfilled; {missing} runs retain legacy commit groups; "
          f"{controls} complete rate rows marked control or not -> {args.db}")


if __name__ == "__main__":
    main()
