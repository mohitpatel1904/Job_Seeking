"""Find the market database and load its tables for both dashboard pages."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

from jobmarket import config

REQUIRED = ("jobs", "job_skills", "field_skill_demand", "field_summary")
OPTIONAL = ("daily_snapshot",)

RUN_HINT = (
    "No market data found. Build it with the pipeline:\n\n"
    "```\npython -m jobmarket run\n```\n\n"
    "This writes `data/dashboard.duckdb`. The online version reads `deploy/market.duckdb` instead."
)


@dataclass
class Market:
    jobs: pd.DataFrame
    job_skills: pd.DataFrame
    demand: pd.DataFrame
    summary: pd.DataFrame
    daily: pd.DataFrame
    path: str


def db_path() -> Path | None:
    """The pipeline's dashboard copy first, then the deployed snapshot, else None."""
    for path in (Path(config.DASHBOARD_DB_PATH), Path(config.PROJECT_ROOT) / "deploy" / "market.duckdb"):
        if path.exists():
            return path
    return None


def _read(con: duckdb.DuckDBPyConnection, table: str) -> pd.DataFrame:
    cols = [r[0] for r in con.execute(f"DESCRIBE {table}").fetchall()]
    keep = ", ".join(f'"{c}"' for c in cols if c != "description")
    return con.execute(f"SELECT {keep} FROM {table}").df()


@st.cache_data(ttl=600, show_spinner=False)
def _load(path: str) -> dict[str, pd.DataFrame]:
    con = duckdb.connect(path, read_only=True)
    try:
        tables = {r[0] for r in con.execute("SELECT table_name FROM information_schema.tables").fetchall()}
        missing = [t for t in REQUIRED if t not in tables]
        if missing:
            raise RuntimeError(f"the database has no {', '.join(missing)} table")
        out = {t: _read(con, t) for t in REQUIRED}
        for t in OPTIONAL:
            out[t] = _read(con, t) if t in tables else pd.DataFrame(columns=["day", "role", "live_postings"])
    finally:
        con.close()
    jobs = out["jobs"].copy()
    if "is_duplicate" in jobs.columns:
        jobs = jobs[~jobs["is_duplicate"].fillna(False).astype(bool)].copy()
    for col in ("first_seen", "last_seen"):
        if col in jobs.columns:
            jobs[col] = pd.to_datetime(jobs[col])
    out["jobs"] = jobs.reset_index(drop=True)
    return out


def load_market() -> Market | None:
    """Load all tables, or show what to do and return None."""
    path = db_path()
    if path is None:
        st.error(RUN_HINT)
        return None
    try:
        t = _load(str(path))
    except Exception as e:  # file locked, tables missing, broken file
        st.error(f"Could not read the market data ({e}).\n\n" + RUN_HINT)
        return None
    return Market(t["jobs"], t["job_skills"], t["field_skill_demand"], t["field_summary"], t["daily_snapshot"], str(path))
