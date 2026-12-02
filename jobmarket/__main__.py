"""Command line entry point.

    python -m jobmarket run         collect + load + check + transform + publish + snapshot (the daily run)
    python -m jobmarket collect     fetch and write raw files
    python -m jobmarket load        load new raw files into DuckDB
    python -m jobmarket check       data quality checks on the newest fetch of each source
    python -m jobmarket transform   dbt build (models + tests)
    python -m jobmarket freshness   dbt source freshness (warns after 30 h without new data)
    python -m jobmarket publish     copy the warehouse to the file the dashboard reads
    python -m jobmarket snapshot    write deploy/market.duckdb, the small copy the online app reads
    python -m jobmarket stats       print a short summary

Airflow runs the same steps as separate tasks (airflow/dags/jobmarket_daily.py).
"""

import argparse
import logging
import sys

from .config import LOG_DIR
from .sources import SOURCES


def _setup_logging() -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.StreamHandler(sys.stdout), logging.FileHandler(LOG_DIR / "pipeline.log", encoding="utf-8")],
    )


def _stats() -> None:
    from .config import DASHBOARD_DB_PATH
    from .warehouse import connect

    con = connect(DASHBOARD_DB_PATH, read_only=True)
    print(con.execute(
        "SELECT role AS field, count(*) AS postings, round(avg(CASE german WHEN 'required' THEN 1 ELSE 0 END) * 100) AS pct_german_required "
        "FROM jobs WHERE NOT is_duplicate GROUP BY role ORDER BY postings DESC"
    ).df().to_string(index=False))
    print("\nTop 5 skills per field (Germany):")
    print(con.execute(
        """
        SELECT j.role, s.skill, count(*) AS postings
        FROM job_skills s JOIN jobs j USING (source, source_id)
        WHERE NOT j.is_duplicate
        GROUP BY j.role, s.skill
        QUALIFY row_number() OVER (PARTITION BY j.role ORDER BY count(*) DESC) <= 5
        ORDER BY j.role, postings DESC
        """
    ).df().to_string(index=False))
    print("\nField profiles, last 30 days (field_summary):")
    print(con.execute(
        "SELECT role, postings, pct_german_required AS german_req, pct_remote AS remote, pct_junior AS junior, "
        "pct_senior AS senior, median_days_online AS days_online FROM field_summary ORDER BY postings DESC"
    ).df().to_string(index=False))


def collect_step(sources: list[str], max_pages: int) -> list[str]:
    from .collect import collect

    ok = []
    for name in sources:
        try:
            collect(name, max_pages=max_pages)
            ok.append(name)
        except Exception:
            # One broken source should not stop the others.
            logging.getLogger("jobmarket").exception("collect failed for %s", name)
    return ok


def load_step() -> None:
    from .warehouse import connect, load_raw

    con = connect()
    load_raw(con)
    con.close()


def check_step(sources: list[str]) -> None:
    from .quality import check_latest
    from .warehouse import connect

    con = connect()
    try:
        for name in sources:
            check_latest(con, name)
    finally:
        con.close()


def transform_step() -> None:
    from .dbt_runner import run_dbt

    run_dbt(["build"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jobmarket")
    parser.add_argument("command", choices=["run", "collect", "load", "check", "transform", "freshness", "publish", "snapshot", "stats"])
    parser.add_argument("--source", action="append", choices=list(SOURCES), help="repeatable; default is all sources")
    parser.add_argument("--max-pages", type=int, default=100)
    args = parser.parse_args(argv)
    _setup_logging()
    sources = args.source or list(SOURCES)

    if args.command == "stats":
        _stats()
        return 0
    if args.command == "collect":
        return 0 if len(collect_step(sources, args.max_pages)) == len(sources) else 1
    if args.command == "load":
        load_step()
    elif args.command == "check":
        check_step(sources)
    elif args.command == "transform":
        transform_step()
    elif args.command == "freshness":
        from .dbt_runner import run_dbt

        run_dbt(["source", "freshness"])
    elif args.command == "publish":
        from .dbt_runner import publish

        publish()
    elif args.command == "snapshot":
        from .snapshot import export_snapshot

        export_snapshot()
    elif args.command == "run":
        collected = collect_step(sources, args.max_pages)
        load_step()
        check_step(collected)  # raises QualityError and stops the run if the new data looks wrong
        transform_step()
        from .dbt_runner import publish

        publish()
        from .snapshot import export_snapshot

        export_snapshot()
        if len(collected) < len(sources):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
