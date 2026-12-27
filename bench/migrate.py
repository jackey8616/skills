#!/usr/bin/env python3
"""Explicit, offline migration of an existing benchmark database; never starts an evaluation.

    python3 bench/migrate.py [--db <path>]

Adds the columns bench.py's schema has and the database lacks, each last in
its table, in the schema's order: benchmark_runs' skills_hash, concurrency,
suites_hash and suites_partial, then complete_results' control and suite.
A past run's suites_hash, suites_partial and every past row's suite stay
NULL: no suites/ existed, and a NULL suite is a skill's row.
Backfills missing skills hashes from local Git trees. Unavailable revisions
retain NULL and their legacy commit groups; repeating the migration can fill
these after history is made available. A past run's concurrency stays NULL:
nothing recorded it.
Marks each complete_results row with no control yet from its run's skills
tree, read by its skills_hash, never its commit: 1 when the case's
post-check.sh says `# a control case:` there, 0 when it doesn't or can't be
read there (docs/writing-cases.md). A row whose run has no skills hash, or
whose tree isn't in the clone, stays NULL, which the dashboard takes for not
a control; repeating the migration can mark it once the tree is there. No
other row or column is changed, and nothing is fetched.
"""

import argparse
import sqlite3
from pathlib import Path

from bench import DEFAULT_DB, controls, skills_hash


def migrate(db):
    """Migrate `db` in one transaction: (runs backfilled, runs left with no
    skills hash, result rows marked, of them controls, result rows left
    unmarked)."""
    # mode=rw refuses a typo rather than creating an empty database.
    con = sqlite3.connect(Path(db).resolve().as_uri() + "?mode=rw", uri=True)
    try:
        con.execute("BEGIN IMMEDIATE")
        columns = {r[1] for r in con.execute("PRAGMA table_info(benchmark_runs)")}
        if not {"id", "commit_sha"} <= columns:
            raise ValueError("not a benchmark database: benchmark_runs needs id and commit_sha")
        # A database with no complete_results table yet gets it from bench.py's
        # schema when it next records: nothing of it to add or mark here.
        results = {r[1] for r in con.execute("PRAGMA table_info(complete_results)")}
        if results and not {"benchmark_run_id", "skill", "case_name"} <= results:
            raise ValueError("not a benchmark database: complete_results needs benchmark_run_id, skill and case_name")
        if "skills_hash" not in columns:
            con.execute("ALTER TABLE benchmark_runs ADD COLUMN skills_hash TEXT")
        if "concurrency" not in columns:
            con.execute("ALTER TABLE benchmark_runs ADD COLUMN concurrency INTEGER")
        if "suites_hash" not in columns:
            con.execute("ALTER TABLE benchmark_runs ADD COLUMN suites_hash TEXT")
        if "suites_partial" not in columns:
            con.execute("ALTER TABLE benchmark_runs ADD COLUMN suites_partial INTEGER")
        if results and "control" not in results:
            con.execute("ALTER TABLE complete_results ADD COLUMN control INTEGER")
        if results and "suite" not in results:
            con.execute("ALTER TABLE complete_results ADD COLUMN suite TEXT")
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
        # The rows still to mark, by the skills tree their run recorded.
        unmarked = con.execute(
            "SELECT DISTINCT b.skills_hash, c.skill, c.case_name FROM complete_results c"
            " JOIN benchmark_runs b ON b.id = c.benchmark_run_id"
            " WHERE c.control IS NULL AND b.skills_hash IS NOT NULL ORDER BY 1, 2, 3").fetchall() if results else []
        by_tree = {}
        for tree, skill, case in unmarked:
            by_tree.setdefault(tree, []).append((skill, case))
        marked = 0
        for tree, cases in by_tree.items():
            kinds = controls(tree, cases)
            if kinds is None:
                continue
            for (skill, case), control in kinds.items():
                marked += con.execute(
                    "UPDATE complete_results SET control=? WHERE control IS NULL AND skill=? AND case_name=?"
                    " AND benchmark_run_id IN (SELECT id FROM benchmark_runs WHERE skills_hash=?)",
                    (control, skill, case, tree)).rowcount
        left, control_rows = con.execute(
            "SELECT count(*) - count(control), count(CASE WHEN control = 1 THEN 1 END) FROM complete_results"
        ).fetchone() if results else (0, 0)
        con.commit()
        return updated, missing, marked, control_rows, left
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
        updated, missing, marked, control_rows, left = migrate(args.db)
    except (OSError, ValueError, sqlite3.Error) as e:
        p.exit(1, f"migrate: {e}\n")
    print(f"migrate: {updated} runs backfilled; {missing} runs retain legacy commit groups; "
          f"{marked} complete rate rows marked; {control_rows} rows are controls; "
          f"{left} rows left unmarked, their skills tree unavailable -> {args.db}")


if __name__ == "__main__":
    main()
