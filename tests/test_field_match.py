from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from jobmarket.field_match import MIN_SCORE, _idf, _top_skills, rank_fields

# role -> {skill: share}. Git and Agile sit near the top of every field, like in real data.
_DEMAND = {
    "backend": {"Java": 0.6, "Spring": 0.5, "PostgreSQL": 0.4, "Kafka": 0.3, "Microservices": 0.3,
                "REST APIs": 0.3, "Git": 0.5, "Agile / Scrum": 0.4},
    "frontend": {"React": 0.6, "TypeScript": 0.5, "JavaScript": 0.5, "HTML / CSS": 0.4, "Figma": 0.2,
                 "Git": 0.5, "Agile / Scrum": 0.4},
    "data_analyst": {"SQL": 0.6, "Power BI": 0.5, "Excel": 0.5, "Tableau": 0.3, "Python": 0.3,
                     "Git": 0.3, "Agile / Scrum": 0.4},
    "fullstack": {"React": 0.4, "TypeScript": 0.4, "Node.js": 0.4, "Java": 0.3, "PostgreSQL": 0.3,
                  "Git": 0.5, "Agile / Scrum": 0.4},
    "software_general": {"Java": 0.3, "Python": 0.3, "C++": 0.3, "TypeScript": 0.2, "Git": 0.5,
                         "Agile / Scrum": 0.4},
}


def _demand() -> pd.DataFrame:
    rows = []
    for role, skills in _DEMAND.items():
        ranked = sorted(skills.items(), key=lambda kv: (-kv[1], kv[0]))
        for rank, (skill, share) in enumerate(ranked, 1):
            rows.append({"role": role, "skill": skill, "category": "x", "postings": int(share * 100),
                         "role_postings": 100, "share": share, "rank_in_role": rank})
    return pd.DataFrame(rows)


def _profile(skills, titles=(), evidence="used"):
    if not isinstance(skills, dict):
        skills = {s: evidence for s in skills}
    return SimpleNamespace(skills=skills, job_titles=list(titles))


def _order(ranking):
    return [f.role for f in ranking.fields]


def _score(ranking, role):
    return next(f for f in ranking.fields if f.role == role)


def test_backend_profile_ranks_backend_first():
    r = rank_fields(_profile(["Java", "Spring", "PostgreSQL", "Kafka", "Git"]), _demand())
    assert _order(r)[0] == "backend"
    assert r.enough_information
    assert "Backend" in r.message
    best = r.fields[0]
    assert best.label == "Backend Developer"
    assert ("Java", "used", 0.6) in best.matched
    assert best.missing == [("Agile / Scrum", 0.4), ("Microservices", 0.3), ("REST APIs", 0.3)]
    assert 2 <= len(best.reasons) <= 3


def test_frontend_profile_ranks_frontend_first():
    r = rank_fields(_profile(["React", "TypeScript", "JavaScript", "HTML / CSS", "Git"]), _demand())
    assert _order(r)[0] == "frontend"
    assert r.enough_information


def test_data_analyst_profile_ranks_data_analyst_first():
    r = rank_fields(_profile(["SQL", "Power BI", "Excel", "Tableau", "Agile / Scrum"]), _demand())
    assert _order(r)[0] == "data_analyst"


def test_listed_counts_less_than_used():
    skills = ["Java", "Spring", "PostgreSQL", "Kafka"]
    used = _score(rank_fields(_profile(skills, evidence="used"), _demand()), "backend")
    listed = _score(rank_fields(_profile(skills, evidence="listed"), _demand()), "backend")
    assert listed.coverage == pytest.approx(used.coverage / 2, abs=1e-3)
    assert listed.score < used.score


def test_title_bonus_moves_a_close_call():
    # React and TypeScript lean frontend, Java and PostgreSQL lean backend.
    skills = ["React", "TypeScript", "JavaScript", "Java", "PostgreSQL", "Spring"]
    plain = rank_fields(_profile(skills), _demand())
    titled = rank_fields(_profile(skills, titles=["Backend Developer (Java)"]), _demand())
    assert _order(plain)[0] != "backend"
    assert _order(titled)[0] == "backend"
    best = titled.fields[0]
    assert best.title_bonus > 0
    assert any("Backend Developer (Java)" in reason for reason in best.reasons)
    # The bonus only goes to the matching field.
    assert all(f.title_bonus == 0 for f in titled.fields[1:])


def test_generic_skills_do_not_decide_the_field():
    top = _top_skills(_demand(), 30)
    idf = _idf(top)
    # Git is in all 5 fields' lists, Spring only in backend's.
    assert idf["Git"] < 0.15
    assert idf["Spring"] == pytest.approx(1.0)

    # Adding Git and Agile to a frontend profile does not change the winner.
    base = ["React", "TypeScript", "HTML / CSS"]
    a = rank_fields(_profile(base + ["Python"]), _demand())
    b = rank_fields(_profile(base + ["Python", "Git", "Agile / Scrum"]), _demand())
    assert _order(a)[0] == _order(b)[0] == "frontend"

    # Only generic skills: no field is named, even with enough skills found.
    r = rank_fields(_profile(["Git", "Agile / Scrum", "Linux", "Windows", "Bash / shell"]), _demand())
    assert not r.enough_information
    assert r.fields[0].score < MIN_SCORE
    assert "cannot tell" in r.message


def test_too_few_skills_is_not_enough_information():
    r = rank_fields(_profile(["Java", "Spring"]), _demand())
    assert not r.enough_information
    assert r.message == "We found only 2 skills in your resume, not enough to tell your field."
    # The ranking is still filled so the app can show it if it wants.
    assert _order(r)[0] == "backend"


def test_unknown_skill_names_do_not_count_toward_the_minimum():
    r = rank_fields(_profile(["Java", "Spring", "Teamwork", "Communication"]), _demand())
    assert not r.enough_information


def test_software_general_only_wins_when_clearly_ahead():
    # Java and Python score the same raw coverage-ish for general and backend; general must not win.
    close = rank_fields(_profile(["Java", "Python", "PostgreSQL", "Spring"]), _demand())
    assert _order(close)[0] == "backend"
    # A C++ / Python / Java profile has nothing more specific, so general wins.
    clear = rank_fields(_profile(["C++", "Python", "Java", "TypeScript"]), _demand())
    assert _order(clear)[0] == "software_general"


def test_same_input_gives_same_output():
    profile = _profile({"Java": "used", "React": "listed", "SQL": "used", "Git": "used", "Excel": "listed"})
    demand = _demand()
    first = rank_fields(profile, demand)
    second = rank_fields(profile, demand)
    shuffled = rank_fields(profile, demand.sample(frac=1, random_state=7).reset_index(drop=True))
    assert first == second == shuffled


def test_ties_are_broken_by_role_name():
    demand = pd.DataFrame([
        {"role": "frontend", "skill": "React", "share": 0.5},
        {"role": "backend", "skill": "Java", "share": 0.5},
    ])
    r = rank_fields(_profile(["React", "Java", "SQL", "Git"]), demand)
    assert [f.score for f in r.fields] == [1.0, 1.0]
    assert _order(r) == ["backend", "frontend"]


def test_skill_names_match_case_insensitively():
    r = rank_fields(_profile(["java", "spring", "postgresql", "KAFKA"]), _demand())
    assert _order(r)[0] == "backend"
    assert r.enough_information


def test_empty_demand():
    r = rank_fields(_profile(["Java", "Spring", "SQL", "Git"]), pd.DataFrame(columns=["role", "skill", "share"]))
    assert r.fields == [] and not r.enough_information


_DB = Path(__file__).resolve().parents[1] / "data" / "dashboard.duckdb"
_MAIN_DB = Path(r"C:\Users\mohit\Desktop\Job-market pipeline\data\dashboard.duckdb")


def _live_demand() -> pd.DataFrame | None:
    duckdb = pytest.importorskip("duckdb")
    path = _DB if _DB.exists() else _MAIN_DB
    if not path.exists():
        return None
    con = duckdb.connect(str(path), read_only=True)
    try:
        tables = {t[0] for t in con.sql("show tables").fetchall()}
        if "field_skill_demand" in tables:
            return con.sql("select * from field_skill_demand").df()
        if not {"jobs", "job_skills"} <= tables:
            return None
        # Same shape as phase 3's table, built from what is there today.
        return con.sql("""
            with j as (
                select source, source_id, role from jobs
                where role is not null and not coalesce(is_duplicate, false) and country = 'Germany'
            ),
            rp as (select role, count(*) as role_postings from j group by role)
            select j.role, s.skill, any_value(s.category) as category,
                   count(distinct j.source || ':' || j.source_id) as postings, rp.role_postings,
                   count(distinct j.source || ':' || j.source_id) / rp.role_postings as share
            from j join job_skills s using (source, source_id) join rp using (role)
            group by j.role, s.skill, rp.role_postings
        """).df()
    finally:
        con.close()


def test_live_data_ranks_clear_profiles_sensibly():
    demand = _live_demand()
    if demand is None or demand.empty:
        pytest.skip("no dashboard.duckdb with job data")

    analyst = rank_fields(_profile({"SQL": "used", "Power BI": "used", "Excel": "used", "Tableau": "listed",
                                    "Reporting / dashboards": "used", "Python": "listed"}), demand)
    assert analyst.enough_information
    assert "data_analyst" in _order(analyst)[:2]

    ai = rank_fields(_profile(["Python", "PyTorch", "LLMs", "RAG", "Machine learning", "Deep learning", "NLP"]), demand)
    assert _order(ai)[0] == "ai_ml"

    generic = rank_fields(_profile(["Git", "Agile / Scrum", "Jira / Confluence", "Python"], evidence="listed"), demand)
    assert not generic.enough_information
