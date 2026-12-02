import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Everything the pipeline writes lives under DATA_DIR. Override with an env var for tests.
DATA_DIR = Path(os.environ.get("JOBMARKET_DATA_DIR", PROJECT_ROOT / "data"))
RAW_DIR = DATA_DIR / "raw"
LOG_DIR = DATA_DIR / "logs"
DB_PATH = DATA_DIR / "warehouse.duckdb"
# The dashboard reads a copy, so it never holds a lock on the file the pipeline writes.
DASHBOARD_DB_PATH = DATA_DIR / "dashboard.duckdb"

DBT_DIR = PROJECT_ROOT / "dbt"

# Small committed copy of the marts for the online app (see jobmarket/snapshot.py).
# It lives in the repo, not under DATA_DIR, because Streamlit Cloud deploys from git.
SNAPSHOT_PATH = PROJECT_ROOT / "deploy" / "market.duckdb"

PROFILE_PATH = PROJECT_ROOT / "profile.json"

# Sent with every request so the API owner can see who is calling.
USER_AGENT = "job-market-pipeline/0.1 (personal portfolio project)"
