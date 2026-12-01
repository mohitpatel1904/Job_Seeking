"""Step 2: load raw files into DuckDB.

Tables written here
    loaded_files   one row per raw file already loaded (makes `load` safe to rerun)
    raw_jobs       one row per job per fetch, payload kept as JSON
    pipeline_runs  one row per pipeline step

Everything after raw_jobs is built by dbt (see dbt/models).
"""

import gzip
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pandas as pd

from .config import DB_PATH, RAW_DIR

log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS loaded_files (
    file VARCHAR PRIMARY KEY,
    loaded_at TIMESTAMP,
    n_rows INTEGER
);
CREATE TABLE IF NOT EXISTS raw_jobs (
    source VARCHAR,
    source_id VARCHAR,
    fetched_at TIMESTAMP,
    payload JSON,
    file VARCHAR
);
CREATE TABLE IF NOT EXISTS pipeline_runs (
    step VARCHAR,
    started_at TIMESTAMP,
    finished_at TIMESTAMP,
    detail VARCHAR
);
"""


def connect(db_path: Path | None = None, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    db_path = Path(db_path or DB_PATH)
    if not read_only:
        db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path), read_only=read_only)
    if not read_only:
        con.execute(SCHEMA)
    return con


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _log_run(con, step: str, started: datetime, detail: str) -> None:
    con.execute("INSERT INTO pipeline_runs VALUES (?, ?, ?, ?)", [step, started, _now(), detail])


def load_raw(con: duckdb.DuckDBPyConnection, raw_dir: Path | None = None) -> int:
    """Insert every raw file that is not in loaded_files yet. Returns the number of new rows."""
    started = _now()
    raw_dir = Path(raw_dir or RAW_DIR)
    done = {r[0] for r in con.execute("SELECT file FROM loaded_files").fetchall()}
    total = 0
    for path in sorted(raw_dir.glob("*/*/*.jsonl.gz")):
        key = path.relative_to(raw_dir).as_posix()
        if key in done:
            continue
        rows = []
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                rec = json.loads(line)
                rows.append((rec["source"], rec["source_id"], rec["fetched_at"], json.dumps(rec["payload"], ensure_ascii=False), key))
        df = pd.DataFrame(rows, columns=["source", "source_id", "fetched_at", "payload", "file"])
        df["fetched_at"] = pd.to_datetime(df["fetched_at"])
        # One transaction per file: either the whole file is in, or none of it and it is retried next time.
        con.execute("BEGIN")
        try:
            con.register("incoming", df)
            con.execute("INSERT INTO raw_jobs SELECT source, source_id, fetched_at, payload::JSON, file FROM incoming")
            con.unregister("incoming")
            con.execute("INSERT INTO loaded_files VALUES (?, ?, ?)", [key, _now(), len(df)])
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise
        log.info("loaded %s rows from %s", len(df), key)
        total += len(df)
    _log_run(con, "load", started, f"{total} new rows")
    return total
