"""Small copy of the marts for the online app.

Streamlit Community Cloud deploys from the GitHub repo and cannot reach the laptop that
runs the pipeline, so the online app reads a committed file, deploy/market.duckdb.
It holds only the mart tables the app needs, without the long description column,
and only postings last seen in the last 60 days, so the file stays small enough for git.

The 60 days count back from the newest last_seen in the data, not from today. If the
pipeline has not run for a while, the snapshot still has the last 60 days it knows about.
"""

import logging
from pathlib import Path

import duckdb

from .config import DASHBOARD_DB_PATH, SNAPSHOT_PATH

log = logging.getLogger(__name__)

WINDOW_DAYS = 60
TABLES = ["jobs", "job_skills", "daily_snapshot", "field_skill_demand", "field_summary"]


def _sql_path(p: Path) -> str:
    return p.as_posix().replace("'", "''")


def export_snapshot(db_path: Path | None = None, out_path: Path | None = None, days: int = WINDOW_DAYS) -> Path:
    """Write the snapshot file and return its path. The source database is opened read-only."""
    src = Path(db_path or DASHBOARD_DB_PATH)
    dst = Path(out_path or SNAPSHOT_PATH)
    if not src.exists():
        raise FileNotFoundError(f"source database not found: {src} (run the pipeline and publish first)")
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".tmp")
    tmp.unlink(missing_ok=True)
    Path(str(tmp) + ".wal").unlink(missing_ok=True)

    con = duckdb.connect()  # in memory; both files are attached
    try:
        con.execute(f"ATTACH '{_sql_path(src)}' AS src (READ_ONLY)")
        con.execute(f"ATTACH '{_sql_path(tmp)}' AS snap")
        jobs_cols = [
            r[0] for r in con.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_catalog = 'src' AND table_name = 'jobs' AND column_name <> 'description' "
                "ORDER BY ordinal_position"
            ).fetchall()
        ]
        if not jobs_cols:
            raise RuntimeError(f"no jobs table in {src}")
        cutoff = con.execute(
            f"SELECT max(last_seen) - INTERVAL {int(days)} DAY FROM src.jobs"
        ).fetchone()[0]
        cols = ", ".join(f'"{c}"' for c in jobs_cols)
        if cutoff is None:  # empty jobs table: keep the structure, no rows
            con.execute(f"CREATE TABLE snap.jobs AS SELECT {cols} FROM src.jobs")
        else:
            con.execute(f"CREATE TABLE snap.jobs AS SELECT {cols} FROM src.jobs WHERE last_seen >= ?", [cutoff])
        con.execute(
            "CREATE TABLE snap.job_skills AS SELECT s.* FROM src.job_skills AS s "
            "WHERE EXISTS (SELECT 1 FROM snap.jobs AS j WHERE j.source = s.source AND j.source_id = s.source_id)"
        )
        if cutoff is None:
            con.execute("CREATE TABLE snap.daily_snapshot AS SELECT * FROM src.daily_snapshot")
        else:
            con.execute(
                "CREATE TABLE snap.daily_snapshot AS SELECT * FROM src.daily_snapshot WHERE day >= CAST(? AS DATE)",
                [cutoff],
            )
        # These two already cover a 30-day window, so they are copied as they are.
        con.execute("CREATE TABLE snap.field_skill_demand AS SELECT * FROM src.field_skill_demand")
        con.execute("CREATE TABLE snap.field_summary AS SELECT * FROM src.field_summary")
        counts = {t: con.execute(f"SELECT count(*) FROM snap.{t}").fetchone()[0] for t in TABLES}
        con.execute("DETACH snap")
    finally:
        con.close()

    tmp.replace(dst)
    size_mb = dst.stat().st_size / 1e6
    log.info("snapshot %s: %.2f MB, rows %s", dst, size_mb, counts)
    return dst
