"""Dashboard pages, run with Streamlit's AppTest against a tiny DuckDB built here."""

from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import duckdb
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from app.report import build_report
from app.resume_page import missing_skills
from jobmarket import config
from jobmarket.field_match import rank_fields
from jobmarket.roles import FIELD_LABELS

ROOT = Path(__file__).resolve().parent.parent
DASHBOARD = str(ROOT / "app" / "dashboard.py")

BACKEND_SKILLS = ["Java", "Spring", "PostgreSQL", "Docker", "Kubernetes", "Kafka"]
DATA_SKILLS = ["Python", "SQL", "Airflow", "Spark", "dbt", "Docker"]


def _postings() -> tuple[pd.DataFrame, pd.DataFrame]:
    now = datetime(2026, 12, 1, 8, 0)
    jobs, skills = [], []
    for i in range(6):
        for role, names, title in (
            ("backend", BACKEND_SKILLS, "Backend Developer"),
            ("data_engineering", DATA_SKILLS, "Data Engineer"),
        ):
            sid = f"{role}-{i}"
            jobs.append(
                dict(
                    source="test", source_id=sid, title=f"{title} {i}", company=f"Firma {i}",
                    location="Berlin", country="DE", remote=i % 2 == 0, url=f"https://example.com/{sid}",
                    posted_at=now - timedelta(days=i), first_seen=now - timedelta(days=i + 7),
                    last_seen=now, days_seen=i + 7, role=role,
                    seniority="senior" if i < 2 else "not stated", language="en",
                    german="required" if i == 0 else "not mentioned", n_skills=len(names) - i % 3,
                    dedup_key=sid, description=f"secret text {sid}", is_duplicate=False,
                )
            )
            # posting i asks for the first 6 - i%3 skills, so shares differ per skill
            for name in names[: len(names) - i % 3]:
                skills.append(dict(source="test", source_id=sid, skill=name, category="tool"))
    return pd.DataFrame(jobs), pd.DataFrame(skills)


def build_db(path: Path, with_description: bool = True) -> Path:
    jobs, skills = _postings()
    if not with_description:
        jobs = jobs.drop(columns=["description"])
    con = duckdb.connect(str(path))
    con.register("jobs_df", jobs)
    con.register("skills_df", skills)
    con.execute("CREATE TABLE jobs AS SELECT * FROM jobs_df")
    con.execute("CREATE TABLE job_skills AS SELECT * FROM skills_df")
    con.execute(
        """
        CREATE TABLE field_skill_demand AS
        WITH rp AS (SELECT role, count(*) AS role_postings FROM jobs GROUP BY role)
        SELECT j.role, s.skill, any_value(s.category) AS category, count(*) AS postings,
               any_value(rp.role_postings) AS role_postings,
               count(*) / any_value(rp.role_postings) AS share,
               row_number() OVER (PARTITION BY j.role ORDER BY count(*) DESC, s.skill) AS rank_in_role
        FROM job_skills s JOIN jobs j USING (source, source_id) JOIN rp USING (role)
        GROUP BY j.role, s.skill
        """
    )
    con.execute(
        """
        CREATE TABLE field_summary AS
        SELECT role, count(*) AS postings,
               round(100.0 * avg(CASE WHEN german = 'required' THEN 1 ELSE 0 END), 1) AS pct_german_required,
               round(100.0 * avg(CASE WHEN remote THEN 1 ELSE 0 END), 1) AS pct_remote,
               0.0 AS pct_intern, 0.0 AS pct_junior,
               round(100.0 * avg(CASE WHEN seniority = 'senior' THEN 1 ELSE 0 END), 1) AS pct_senior,
               0.0 AS pct_lead,
               round(100.0 * avg(CASE WHEN seniority = 'not stated' THEN 1 ELSE 0 END), 1) AS pct_not_stated,
               median(days_seen)::DOUBLE AS median_days_online, NULL AS top_skills
        FROM jobs GROUP BY role
        """
    )
    con.execute(
        "CREATE TABLE daily_snapshot AS SELECT DATE '2026-12-01' AS day, role, 'DE' AS country, "
        "count(*) AS live_postings FROM jobs GROUP BY role"
    )
    con.close()
    return path


@pytest.fixture
def market_db(tmp_path, monkeypatch):
    db = build_db(tmp_path / "dashboard.duckdb")
    monkeypatch.setattr(config, "DASHBOARD_DB_PATH", db)
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    return db


BACKEND_PROFILE = dict(
    skills={"Java": "used", "Spring": "used", "PostgreSQL": "used", "Docker": "listed", "Git": "listed"},
    job_titles=["Backend Developer"],
    warnings=["Test warning from the parser."],
)


def results_app(profile: dict, without_job_match: bool = False) -> AppTest:
    script = f"""
from types import SimpleNamespace
from app import data, resume_page
if {without_job_match!r}:
    resume_page.match_jobs = None
profile = SimpleNamespace(**{profile!r})
resume_page.render_results(profile, data.load_market())
"""
    return AppTest.from_string(script, default_timeout=30)


def all_text(at: AppTest) -> str:
    parts = [e.value for kind in ("markdown", "info", "warning", "error", "caption", "title", "subheader") for e in at.get(kind)]
    return "\n".join(str(p) for p in parts)


def test_resume_page_without_upload(market_db):
    at = AppTest.from_file(DASHBOARD, default_timeout=30).run()
    assert not at.exception
    assert at.title[0].value == "Check my resume"
    assert len(at.get("file_uploader")) == 1
    assert "not saved" in all_text(at)
    assert "No resume uploaded yet" in all_text(at)


def test_resume_results_backend(market_db):
    at = results_app(BACKEND_PROFILE).run()
    assert not at.exception
    text = all_text(at)
    assert "## Backend Developer" in text
    assert "Test warning from the parser." in text
    assert at.selectbox[0].value == "backend"
    assert len(at.get("download_button")) == 1
    assert "Firma" in text or "Job matching is not available yet." in text  # depends on phase 6 being merged
    # switching field updates the facts and missing skills
    at.selectbox[0].set_value("data_engineering").run()
    assert not at.exception
    assert at.session_state["chosen_field"] == "data_engineering"


def test_resume_results_without_job_matching(market_db):
    at = results_app(BACKEND_PROFILE, without_job_match=True).run()
    assert not at.exception
    assert "Job matching is not available yet." in all_text(at)


def test_resume_results_not_enough_information(market_db):
    at = results_app(dict(skills={"Java": "listed"}, job_titles=[], warnings=[])).run()
    assert not at.exception
    assert "not enough to tell your field" in all_text(at)
    assert len(at.selectbox) == 0


def test_market_page_all_fields_and_filters(market_db):
    at = AppTest.from_string("from app import market_page\nmarket_page.render()", default_timeout=30).run()
    assert not at.exception
    field_box = at.sidebar.selectbox[0]
    assert list(field_box.options) == [f"{FIELD_LABELS[f]} ({n})" for f, n in zip(FIELD_LABELS, [6 if f in ("backend", "data_engineering") else 0 for f in FIELD_LABELS])]
    field_box.set_value("data_engineering")
    at.sidebar.radio[0].set_value("German not required")
    at.run()
    assert not at.exception
    assert at.metric[0].value == "5"  # 6 data postings minus the one that requires German
    field_box = at.sidebar.selectbox[0]
    field_box.set_value("ui_ux").run()
    assert not at.exception
    assert "No postings match these filters." in all_text(at)


def test_market_page_has_no_profile_tab(market_db):
    at = AppTest.from_string("from app import market_page\nmarket_page.render()", default_timeout=30).run()
    assert [t.label for t in at.tabs] == ["Skills in demand", "Over time", "Postings"]


def test_falls_back_to_deploy_db(tmp_path, monkeypatch):
    (tmp_path / "deploy").mkdir()
    build_db(tmp_path / "deploy" / "market.duckdb", with_description=False)
    monkeypatch.setattr(config, "DASHBOARD_DB_PATH", tmp_path / "missing.duckdb")
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    at = AppTest.from_string("from app import market_page\nmarket_page.render()", default_timeout=30).run()
    assert not at.exception
    assert at.title[0].value == "German tech job market"


def test_no_data_shows_how_to_run_pipeline(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DASHBOARD_DB_PATH", tmp_path / "missing.duckdb")
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    at = AppTest.from_file(DASHBOARD, default_timeout=30).run()
    assert not at.exception
    assert "python -m jobmarket run" in at.error[0].value


def test_report_has_best_field_and_no_resume_text():
    fpdf = pytest.importorskip("fpdf")
    from jobmarket.resume import parse_resume

    pdf = fpdf.FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=10)
    lines = [
        "Erika Musterfrau", "erika.musterfrau@example.com  +49 151 1234567",
        "Experience", "Backend Developer, Firma GmbH, 2021 - 2024",
        "Built REST services in Java with Spring and PostgreSQL, deployed with Docker.",
        "Skills", "Java, Spring, PostgreSQL, Docker, Git",
    ]
    for line in lines:
        pdf.cell(0, 5, line, new_x="LMARGIN", new_y="NEXT")
    profile = parse_resume(bytes(pdf.output()))

    jobs, skills = _postings()
    demand = (
        skills.merge(jobs[["source_id", "role"]], on="source_id")
        .groupby(["role", "skill"]).size().rename("postings").reset_index()
    )
    demand["share"] = demand["postings"] / 6
    ranking = rank_fields(profile, demand)
    assert ranking.enough_information
    best = ranking.best
    missing = missing_skills(demand, best.role, profile.skills)
    match = SimpleNamespace(
        title="Backend Developer 1", company="Firma 1", location="Berlin", url="https://example.com/b1",
        score=0.8, matched_skills=["Java"], missing_skills=["Kafka"],
    )
    report = build_report(profile.skills, ranking, best, None, missing, [match])

    assert best.label == "Backend Developer"
    assert f"**{best.label}**" in report
    assert "Kafka" in report and "Java" in report
    for private in ("Erika", "Musterfrau", "erika.musterfrau@", "1234567", "Built REST services"):
        assert private not in report
    assert profile.text.strip()[:40] not in report
