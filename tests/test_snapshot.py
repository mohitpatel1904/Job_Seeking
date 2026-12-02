"""export_snapshot on a small hand-made mart database, no dbt needed."""

from datetime import date, datetime, timedelta

import duckdb
import pytest

from jobmarket.snapshot import TABLES, export_snapshot

NEWEST = datetime(2026, 12, 1, 7, 0)


@pytest.fixture
def marts(tmp_path):
    db = tmp_path / "dashboard.duckdb"
    con = duckdb.connect(str(db))
    con.execute(
        """
        CREATE TABLE jobs (source VARCHAR, source_id VARCHAR, title VARCHAR, role VARCHAR,
                           first_seen TIMESTAMP, last_seen TIMESTAMP, description VARCHAR, is_duplicate BOOLEAN)
        """
    )
    rows = [
        ("arbeitnow", "new", "Data Engineer", "data engineer", NEWEST - timedelta(days=3), NEWEST, "long text", False),
        ("arbeitnow", "edge", "ML Engineer", "ml engineer", NEWEST - timedelta(days=70), NEWEST - timedelta(days=60), "x", False),
        ("arbeitnow", "old", "Data Analyst", "data analyst", NEWEST - timedelta(days=90), NEWEST - timedelta(days=61), "y", False),
    ]
    con.executemany("INSERT INTO jobs VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows)
    con.execute("CREATE TABLE job_skills (source VARCHAR, source_id VARCHAR, skill VARCHAR, category VARCHAR)")
    con.executemany(
        "INSERT INTO job_skills VALUES (?, ?, ?, ?)",
        [("arbeitnow", "new", "python", "language"), ("arbeitnow", "edge", "pytorch", "ml"),
         ("arbeitnow", "old", "excel", "tool")],
    )
    con.execute("CREATE TABLE daily_snapshot (day DATE, role VARCHAR, country VARCHAR, live_postings BIGINT)")
    con.executemany(
        "INSERT INTO daily_snapshot VALUES (?, ?, ?, ?)",
        [(date(2026, 12, 1), "data engineer", "DE", 5), (date(2026, 9, 1), "data engineer", "DE", 2)],
    )
    con.execute("CREATE TABLE field_skill_demand AS SELECT 'data engineer' AS role, 'python' AS skill, 1.0 AS share")
    con.execute("CREATE TABLE field_summary AS SELECT 'data engineer' AS role, 1 AS postings")
    con.execute("CREATE TABLE raw_jobs AS SELECT 1 AS x")  # not a mart, must not be copied
    con.close()
    return db


def test_snapshot_tables_columns_and_window(marts, tmp_path):
    out = export_snapshot(marts, tmp_path / "deploy" / "market.duckdb")
    assert out.exists()
    con = duckdb.connect(str(out), read_only=True)
    try:
        tables = {r[0] for r in con.execute("SELECT table_name FROM information_schema.tables").fetchall()}
        assert tables == set(TABLES)

        cols = [r[0] for r in con.execute("DESCRIBE jobs").fetchall()]
        assert "description" not in cols
        assert cols == ["source", "source_id", "title", "role", "first_seen", "last_seen", "is_duplicate"]

        # 60 days back from the newest last_seen: exactly 60 days is kept, 61 is dropped
        ids = sorted(r[0] for r in con.execute("SELECT source_id FROM jobs").fetchall())
        assert ids == ["edge", "new"]
        skills = sorted(r[0] for r in con.execute("SELECT skill FROM job_skills").fetchall())
        assert skills == ["python", "pytorch"]
        days = [r[0] for r in con.execute("SELECT day FROM daily_snapshot").fetchall()]
        assert days == [date(2026, 12, 1)]
        assert con.execute("SELECT count(*) FROM field_summary").fetchone()[0] == 1
    finally:
        con.close()


def test_rerun_replaces_file(marts, tmp_path):
    out = tmp_path / "market.duckdb"
    export_snapshot(marts, out)

    con = duckdb.connect(str(marts))
    con.execute("DELETE FROM jobs WHERE source_id = 'edge'")
    con.close()

    export_snapshot(marts, out)
    con = duckdb.connect(str(out), read_only=True)
    try:
        assert [r[0] for r in con.execute("SELECT source_id FROM jobs").fetchall()] == ["new"]
    finally:
        con.close()
    assert not (tmp_path / "market.duckdb.tmp").exists()


def test_missing_source_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        export_snapshot(tmp_path / "nope.duckdb", tmp_path / "out.duckdb")
