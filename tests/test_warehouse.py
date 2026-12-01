"""End-to-end test of load + quality checks + dbt build on fake raw files, no network."""

import gzip
import json

import pytest

from jobmarket import quality
from jobmarket.dbt_runner import publish, run_dbt
from jobmarket.warehouse import connect, load_raw


def _job(slug, title, company="Acme GmbH", location="Berlin", desc="<p>Python, SQL, Airflow and dbt.</p>", created=1796000000):
    return {
        "slug": slug, "company_name": company, "title": title, "description": desc, "remote": False,
        "url": f"https://www.arbeitnow.com/jobs/{slug}", "tags": ["IT"], "job_types": [], "location": location,
        "created_at": created,
    }


def _write(raw_dir, day, time, jobs):
    d = raw_dir / "arbeitnow" / day
    d.mkdir(parents=True, exist_ok=True)
    with gzip.open(d / f"{time}.jsonl.gz", "wt", encoding="utf-8") as f:
        for j in jobs:
            f.write(json.dumps({"source": "arbeitnow", "source_id": j["slug"], "fetched_at": f"{day}T06:00:00", "payload": j}) + "\n")


@pytest.fixture
def warehouse(tmp_path):
    raw = tmp_path / "raw"
    de = _job("de-1", "Data Engineer (m/w/d)")
    ml = _job("ml-1", "Machine Learning Engineer", desc="<p>PyTorch, RAG and LLMs. Fluent German required.</p>")
    sales = _job("sales-1", "Sales Manager")
    _write(raw, "2026-11-28", "060000", [de, ml, sales])
    # next day: the DE job is still live, plus a repost of it under a new id with another gender tag
    repost = _job("de-2", "Data Engineer (f/m/x)", company="Acme", created=1796100000)
    _write(raw, "2026-11-29", "060000", [de, repost])
    return raw, tmp_path / "w.duckdb"


def test_load_is_idempotent(warehouse):
    raw, db = warehouse
    con = connect(db)
    assert load_raw(con, raw) == 5
    assert load_raw(con, raw) == 0


def test_dbt_build(warehouse):
    raw, db = warehouse
    con = connect(db)
    load_raw(con, raw)
    con.close()

    run_dbt(["build"], db_path=db)
    run_dbt(["build"], db_path=db)  # safe to rerun

    # read from the published copy, the same file the dashboard uses
    published = publish(db_path=db, target=db.with_name("dash.duckdb"))
    con = connect(published, read_only=True)
    rows = dict(con.execute("SELECT source_id, is_duplicate FROM jobs").fetchall())
    assert rows == {"de-1": False, "de-2": True, "ml-1": False}
    assert con.execute("SELECT days_seen FROM jobs WHERE source_id = 'de-1'").fetchone()[0] == 2
    assert con.execute("SELECT role, german, country FROM jobs WHERE source_id = 'ml-1'").fetchone() == ("ai_ml", "required", "Germany")

    skills = {r[0] for r in con.execute("SELECT skill FROM job_skills WHERE source_id = 'de-1'").fetchall()}
    assert {"Python", "SQL", "Airflow", "dbt"} <= skills

    snap = con.execute("SELECT day::VARCHAR, role, sum(live_postings)::INT FROM daily_snapshot GROUP BY 1, 2 ORDER BY 1, 2").fetchall()
    assert snap == [("2026-11-28", "ai_ml", 1), ("2026-11-28", "data_engineering", 1), ("2026-11-29", "data_engineering", 1)]


def test_quality_passes_on_good_data(warehouse, monkeypatch):
    raw, db = warehouse
    monkeypatch.setattr(quality, "MIN_ROWS", 2)
    con = connect(db)
    load_raw(con, raw)
    checks = quality.check_latest(con, "arbeitnow")
    assert all(c.passed for c in checks)
    assert con.execute("SELECT count(*) FROM quality_checks").fetchone()[0] == len(checks)


def test_quality_fails_on_small_fetch(warehouse):
    raw, db = warehouse
    con = connect(db)
    load_raw(con, raw)
    with pytest.raises(quality.QualityError, match="row_count"):
        quality.check_latest(con, "arbeitnow")


def test_quality_fails_on_empty_titles(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    _write(raw, "2026-11-30", "060000", [_job(f"x-{i}", "") for i in range(5)])
    monkeypatch.setattr(quality, "MIN_ROWS", 2)
    con = connect(tmp_path / "w.duckdb")
    load_raw(con, raw)
    with pytest.raises(quality.QualityError, match="empty_title_share"):
        quality.check_latest(con, "arbeitnow")
