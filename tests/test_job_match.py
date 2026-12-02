from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from jobmarket.job_match import JobMatch, match_jobs

NOW = pd.Timestamp("2026-12-01 08:00")

# Git, SQL and Agile appear in most postings, like in the real data.
_COMMON = ["Git", "SQL", "Agile / Scrum"]


def _frames(postings):
    """postings: list of dicts with id, role, skills and optional is_duplicate / age_days."""
    jobs, skills = [], []
    for p in postings:
        jobs.append({
            "source": "arbeitnow",
            "source_id": p["id"],
            "title": p.get("title", p["id"]),
            "company": "Acme",
            "location": "Berlin",
            "url": f"https://example.com/{p['id']}",
            "role": p["role"],
            "seniority": "mid",
            "german": "none",
            "remote": False,
            "first_seen": NOW - pd.Timedelta(days=p.get("age_days", 0) + 1),
            "last_seen": NOW - pd.Timedelta(days=p.get("age_days", 0)),
            "is_duplicate": p.get("is_duplicate", False),
        })
        for s in p["skills"]:
            skills.append({"source": "arbeitnow", "source_id": p["id"], "skill": s, "category": "x"})
    return pd.DataFrame(jobs), pd.DataFrame(skills)


def _profile(skills, evidence="used"):
    if not isinstance(skills, dict):
        skills = {s: evidence for s in skills}
    return SimpleNamespace(skills=skills, job_titles=[])


_MARKET = [
    {"id": "be1", "role": "backend", "skills": ["Java", "Spring", "Kafka", "PostgreSQL", "Docker", "Git", "SQL"]},
    {"id": "be2", "role": "backend", "skills": ["Java", "Spring", "Microservices", "REST APIs", "Git", "Agile / Scrum"]},
    {"id": "fe1", "role": "frontend", "skills": ["React", "TypeScript", "JavaScript", "HTML / CSS", "Git", "Agile / Scrum"]},
    {"id": "fe2", "role": "frontend", "skills": ["Vue.js", "TypeScript", "JavaScript", "Figma", "Git"]},
    {"id": "da1", "role": "data_analyst", "skills": ["Power BI", "Excel", "Tableau", "SQL", "Agile / Scrum"]},
    {"id": "do1", "role": "devops", "skills": ["Terraform", "Kubernetes", "AWS", "Docker", "Git", "SQL"]},
]

_BACKEND = _profile(["Java", "Spring", "Kafka", "PostgreSQL", "Microservices", "REST APIs", "Docker", "Git", "SQL"])


def test_backend_profile_gets_backend_postings_first():
    jobs, js = _frames(_MARKET)
    out = match_jobs(_BACKEND, jobs, js)
    assert [m.source_id for m in out[:2]] == ["be1", "be2"]
    assert all(isinstance(m, JobMatch) for m in out)
    assert out[0].score > out[2].score
    assert 0 < out[-1].score <= 1


def test_fields_are_filled():
    jobs, js = _frames(_MARKET)
    m = match_jobs(_BACKEND, jobs, js)[0]
    assert (m.source, m.title, m.company, m.location, m.role) == ("arbeitnow", "be1", "Acme", "Berlin", "backend")
    assert m.url == "https://example.com/be1"
    assert m.remote is False and m.german == "none" and m.seniority == "mid"
    assert m.missing_skills == []
    assert m.reason.startswith("You have all 7 skills it asks for, including")


def test_rare_skill_overlap_beats_common_skill_overlap():
    # Kafka and Rust appear once each, Git and SQL in every posting.
    postings = [
        {"id": "rare", "role": "backend", "skills": ["Kafka", "SQL"]},
        {"id": "common", "role": "backend", "skills": ["Git", "Rust"]},
    ] + [{"id": f"bg{i}", "role": "frontend", "skills": ["Git", "SQL", "React"]} for i in range(6)]
    jobs, js = _frames(postings)
    # No role filter: the weights come from all eight postings.
    scores = {m.source_id: m.score for m in match_jobs(_profile(["Kafka", "Git"]), jobs, js, top_n=20)}
    assert scores["rare"] > scores["common"]
    # With role="backend" only the two backend postings count, so all four skills are
    # equally rare and both postings tie; the tie goes to source_id.
    out = match_jobs(_profile(["Kafka", "Git"]), jobs, js, role="backend")
    assert [m.source_id for m in out] == ["common", "rare"]
    assert out[0].score == out[1].score


def test_used_beats_listed():
    postings = [
        {"id": "a", "role": "backend", "skills": ["Kafka", "Go", "Git"]},
        {"id": "b", "role": "backend", "skills": ["Docker", "Rust", "Git"]},
    ]
    jobs, js = _frames(postings)
    out = match_jobs(_profile({"Kafka": "used", "Docker": "listed"}), jobs, js)
    assert [m.source_id for m in out] == ["a", "b"]
    assert out[0].score == pytest.approx(2 * out[1].score)


def test_missing_skills_rarest_first_and_case_insensitive():
    postings = [{"id": "p", "role": "backend", "skills": ["Kafka", "Git", "SQL", "Terraform"]}] + [
        {"id": f"bg{i}", "role": "frontend", "skills": ["Git", "SQL", "Terraform"] if i < 2 else ["Git", "SQL"]}
        for i in range(5)
    ]
    jobs, js = _frames(postings)
    out = match_jobs(_profile({"kafka": "used"}), jobs, js)
    assert [m.source_id for m in out] == ["p"]
    assert out[0].matched_skills == ["Kafka"]
    # Terraform is in 3 postings, Git and SQL in 6, so Terraform comes first.
    assert out[0].missing_skills == ["Terraform", "Git", "SQL"]


def test_few_skill_posting_cannot_score_one():
    postings = [
        {"id": "one", "role": "data_engineer", "skills": ["Python"]},
        {"id": "five", "role": "data_engineer", "skills": ["Python", "Airflow", "dbt", "Spark", "Snowflake"]},
    ]
    jobs, js = _frames(postings)
    out = match_jobs(_profile(["Python", "Airflow", "dbt", "Spark", "Snowflake"]), jobs, js)
    assert [m.source_id for m in out] == ["five", "one"]
    assert out[0].score == 1.0
    assert out[1].score < 0.5


def test_duplicates_and_old_postings_are_excluded():
    postings = [
        {"id": "live", "role": "backend", "skills": ["Java", "Spring"]},
        {"id": "dup", "role": "backend", "skills": ["Java", "Spring"], "is_duplicate": True},
        {"id": "old", "role": "backend", "skills": ["Java", "Spring"], "age_days": 20},
        {"id": "edge", "role": "backend", "skills": ["Java", "Spring"], "age_days": 14},
    ]
    jobs, js = _frames(postings)
    ids = {m.source_id for m in match_jobs(_profile(["Java"]), jobs, js)}
    assert ids == {"live", "edge"}
    ids = {m.source_id for m in match_jobs(_profile(["Java"]), jobs, js, live_days=30)}
    assert ids == {"live", "edge", "old"}


def test_role_filter():
    jobs, js = _frames(_MARKET)
    out = match_jobs(_BACKEND, jobs, js, role="devops")
    assert [m.source_id for m in out] == ["do1"]
    assert match_jobs(_BACKEND, jobs, js, role="no_such_role") == []


def test_deterministic_order_and_ties_by_source_id():
    postings = [{"id": i, "role": "backend", "skills": ["Java", "Spring"]} for i in ["c", "a", "b"]]
    jobs, js = _frames(postings)
    first = match_jobs(_profile(["Java"]), jobs, js)
    assert [m.source_id for m in first] == ["a", "b", "c"]
    shuffled_jobs = jobs.sample(frac=1, random_state=1)
    shuffled_js = js.sample(frac=1, random_state=2)
    assert match_jobs(_profile(["Java"]), shuffled_jobs, shuffled_js) == first


def test_top_n_and_fewer_results():
    jobs, js = _frames(_MARKET)
    assert len(match_jobs(_BACKEND, jobs, js, top_n=2)) == 2
    # Only postings that share at least one skill are returned.
    out = match_jobs(_profile(["Figma"]), jobs, js, top_n=10)
    assert [m.source_id for m in out] == ["fe2"]


def test_empty_results():
    jobs, js = _frames(_MARKET)
    assert match_jobs(_profile(["COBOL"]), jobs, js) == []
    assert match_jobs(_profile([]), jobs, js) == []
    assert match_jobs(_BACKEND, jobs.iloc[0:0], js.iloc[0:0]) == []
    assert match_jobs(_BACKEND, jobs, js, top_n=0) == []


_DB = Path(__file__).resolve().parents[1] / "data" / "dashboard.duckdb"


@pytest.mark.skipif(not _DB.exists(), reason="no published dashboard database")
def test_live_data_backend_profile():
    duckdb = pytest.importorskip("duckdb")
    con = duckdb.connect(str(_DB), read_only=True)
    try:
        jobs = con.sql("select * from jobs").df()
        js = con.sql("select * from job_skills").df()
    finally:
        con.close()
    out = match_jobs(_BACKEND, jobs, js, top_n=5)
    assert out
    assert out == sorted(out, key=lambda m: (-m.score, m.source_id, m.source))
    assert all(0 < m.score <= 1 and m.matched_skills for m in out)
