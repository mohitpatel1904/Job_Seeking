"""Run dbt in-process and publish a copy of the warehouse for the dashboard."""

import logging
import os
import sys
from pathlib import Path

from .config import DASHBOARD_DB_PATH, DB_PATH, DBT_DIR, PROJECT_ROOT

log = logging.getLogger(__name__)


def run_dbt(args: list[str], db_path: Path | None = None) -> None:
    from dbt.cli.main import dbtRunner

    os.environ["JOBMARKET_DB"] = str(Path(db_path or DB_PATH).resolve())
    # The dbt Python model imports jobmarket, so the project root has to be importable.
    if str(PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(PROJECT_ROOT))
    full = [*args, "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR)]
    log.info("dbt %s", " ".join(args))
    result = dbtRunner().invoke(full)
    if not result.success:
        raise RuntimeError(f"dbt {' '.join(args)} failed") from result.exception


def publish(db_path: Path | None = None, target: Path | None = None) -> Path:
    """Copy the warehouse to the file the dashboard reads.

    DuckDB allows one writing process per file. Giving the dashboard its own copy means
    an open dashboard never blocks the daily run, and the dashboard never sees half a build.
    """
    from .warehouse import connect

    dst = Path(target or DASHBOARD_DB_PATH)
    tmp = dst.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    # COPY FROM DATABASE goes through DuckDB, so data still in the write-ahead log is included.
    # A plain file copy could miss it.
    con = connect(db_path)
    try:
        current = con.execute("SELECT current_database()").fetchone()[0]
        con.execute(f"ATTACH '{tmp.as_posix()}' AS publish_target")
        con.execute(f'COPY FROM DATABASE "{current}" TO publish_target')
        con.execute("DETACH publish_target")
    finally:
        con.close()
    tmp.replace(dst)
    log.info("published %s", dst)
    return dst
