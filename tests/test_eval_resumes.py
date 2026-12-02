"""Field detection on the made-up resumes in tests/fixtures/resumes/.

This runs the same evaluation as scripts/eval_field_detection.py, but against a small demand
table built here, so it needs no real data. The table copies the top skills each field had on
the real data in early December 2026 (shares rounded), including the generic skills such as
Python, CI/CD, Docker and Git that show up in many fields.
"""

import importlib.util
import sys
from pathlib import Path

import pandas as pd
import pytest

pytest.importorskip("fpdf")

from jobmarket.roles import FIELDS  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("eval_field_detection", ROOT / "scripts" / "eval_field_detection.py")
ev = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = ev  # dataclasses look the module up while the file runs
_spec.loader.exec_module(ev)

# On the real data every fixture lands in the right field (18 of 18 top-1, see README).
# The table below is a cut-down copy of that data, so the bar here is a little lower:
# at least 16 of 18 in the top 3 (89%) and 14 of 18 first (78%). That leaves room for one
# or two close calls to move when the scoring constants or the skill catalog change, but a
# change that breaks a whole group of fields (for example all data roles) fails the test.
MIN_TOP3 = 16 / 18
MIN_TOP1 = 14 / 18

_DEMAND = {
    "ai_ml": {"Python": 0.7, "LLMs": 0.65, "AI agents": 0.45, "Machine learning": 0.35, "RAG": 0.3,
              "AWS": 0.3, "Docker": 0.3, "PyTorch": 0.2, "LLM evaluation": 0.2, "CI/CD": 0.2},
    "backend": {"Python": 0.35, "Java": 0.35, "CI/CD": 0.3, "Docker": 0.3, "Kubernetes": 0.3,
                "Software architecture": 0.3, "Distributed systems": 0.25, "Microservices": 0.2,
                "PostgreSQL": 0.2, "Spring": 0.15, "Kafka": 0.15, "REST APIs": 0.15},
    "data_analyst": {"SQL": 0.55, "Reporting / dashboards": 0.45, "Python": 0.4, "Data quality": 0.3,
                     "Excel": 0.3, "Data modelling": 0.2, "Power BI": 0.2, "Tableau": 0.1},
    "data_engineering": {"Python": 0.85, "SQL": 0.8, "Data modelling": 0.6, "ETL / ELT": 0.6,
                         "Data quality": 0.5, "CI/CD": 0.4, "Data warehouse": 0.4, "Databricks": 0.3,
                         "Spark": 0.3, "Airflow": 0.25, "dbt": 0.25},
    "data_scientist": {"Python": 0.9, "Machine learning": 0.8, "Statistics": 0.7, "SQL": 0.65,
                       "A/B testing": 0.4, "Data quality": 0.3, "scikit-learn": 0.2},
    "devops_cloud": {"Terraform": 0.75, "CI/CD": 0.7, "Kubernetes": 0.6, "Networking": 0.5,
                     "Python": 0.5, "Docker": 0.5, "Linux": 0.45, "Observability": 0.45,
                     "Azure": 0.4, "AWS": 0.4, "Ansible": 0.3, "Helm": 0.2},
    "embedded_robotics": {"Electrical engineering": 0.6, "C++": 0.45, "Embedded systems": 0.45,
                          "Robotics": 0.45, "Python": 0.35, "PLC / Siemens TIA": 0.35, "C": 0.2,
                          "ROS": 0.15, "Microcontrollers": 0.15},
    "frontend": {"TypeScript": 0.8, "HTML / CSS": 0.6, "React": 0.6, "JavaScript": 0.45, "Next.js": 0.4,
                 "Design systems": 0.35, "Vue": 0.3, "Angular": 0.25, "Accessibility": 0.25, "Cypress": 0.25},
    "fullstack": {"TypeScript": 0.6, "React": 0.55, "CI/CD": 0.5, "Docker": 0.45, "PostgreSQL": 0.45,
                  "Node.js": 0.4, "Java": 0.35, "Python": 0.3, "Git": 0.25, "GraphQL": 0.15},
    "it_systems": {"Networking": 0.6, "Microsoft 365": 0.45, "IT support": 0.35,
                   "Active Directory / Entra ID": 0.35, "Fachinformatiker": 0.3, "Windows": 0.3,
                   "Intune / endpoint management": 0.2, "Firewalls": 0.2, "Virtualization": 0.2},
    "mobile": {"Android": 0.9, "iOS": 0.7, "Kotlin": 0.65, "Swift": 0.5, "CI/CD": 0.4, "Flutter": 0.2},
    "qa_test": {"Manual testing": 0.5, "Test automation": 0.45, "CI/CD": 0.35, "Python": 0.3,
                "Playwright": 0.25, "API testing": 0.2, "Selenium": 0.15, "ISTQB": 0.15},
    "sap_erp": {"SAP": 0.95, "SAP S/4HANA": 0.45, "ERP": 0.35, "ABAP": 0.2, "SAP FI/CO": 0.15,
                "SAP MM/SD": 0.15, "Excel": 0.05},
    "security": {"Security compliance": 0.4, "ISO 27001 / ISMS": 0.4, "Identity and access management": 0.35,
                 "Penetration testing": 0.3, "Threat detection": 0.3, "Incident response": 0.3,
                 "SIEM": 0.25, "SOC": 0.25, "Vulnerability management": 0.25, "Kubernetes": 0.25},
    "software_general": {"Python": 0.45, "CI/CD": 0.4, "Docker": 0.25, "Git": 0.25, "AWS": 0.25,
                         "TypeScript": 0.25, "C++": 0.2, "PostgreSQL": 0.2},
    "solutions_engineering": {"Python": 0.45, "LLMs": 0.3, "Observability": 0.25, "TypeScript": 0.2,
                              "AWS": 0.2, "REST APIs": 0.2, "Docker": 0.15},
    "ui_ux": {"Interaction design": 0.75, "Figma": 0.65, "Prototyping": 0.6, "Usability testing": 0.55,
              "Design systems": 0.45, "User research": 0.35, "HTML / CSS": 0.25},
}


def _demand() -> pd.DataFrame:
    rows = [
        {"role": role, "skill": skill, "share": share}
        for role, skills in _DEMAND.items()
        for skill, share in skills.items()
    ]
    return pd.DataFrame(rows)


@pytest.fixture(scope="module")
def fixtures():
    return ev.load_fixtures()


@pytest.fixture(scope="module")
def results(fixtures):
    return ev.evaluate(fixtures, _demand())


def test_fixture_set_covers_the_fields(fixtures):
    assert 15 <= len(fixtures) <= 20
    expected = [f.expected for f in fixtures]
    assert all(e is None or e in FIELDS for e in expected)
    must_have = {
        "backend": 2, "frontend": 2, "fullstack": 1, "mobile": 1, "devops_cloud": 2, "data_analyst": 2,
        "data_scientist": 1, "data_engineering": 1, "ai_ml": 1, "qa_test": 1, "security": 1,
        "embedded_robotics": 1, "sap_erp": 1, "it_systems": 1,
    }
    for field, n in must_have.items():
        assert expected.count(field) >= n, field
    assert any("language: de" in Path(ev.FIXTURES, f.name + ".txt").read_text(encoding="utf-8") for f in fixtures)
    assert sum(not f.enough_information for f in fixtures) >= 1


def test_top3_accuracy(results):
    s = ev.summarize(results)
    misses = [(r.name, r.expected, r.top3) for r in results if r.expected and not r.top3_hit]
    assert s.top3_rate >= MIN_TOP3, misses


def test_top1_accuracy(results):
    s = ev.summarize(results)
    misses = [(r.name, r.expected, r.top3) for r in results if r.expected and not r.top1_hit]
    assert s.top1_rate >= MIN_TOP1, misses


def test_thin_resume_is_not_enough_information(results):
    thin = [r for r in results if not r.expected_enough]
    assert thin
    for r in thin:
        assert r.enough_information is False, r.name


def test_full_resumes_name_a_field(results):
    named = [r for r in results if r.expected_enough]
    assert all(r.enough_information for r in named), [r.name for r in named if not r.enough_information]


def test_evaluation_is_deterministic(fixtures, results):
    again = ev.evaluate(fixtures, _demand())
    assert again == results
    assert ev.report(again, True, "test") == ev.report(results, True, "test")


def test_pdf_is_built_in_memory(fixtures, tmp_path, monkeypatch):
    # No resume text should end up on disk: run in an empty folder and check it stays empty.
    monkeypatch.chdir(tmp_path)
    ev.evaluate(fixtures[:2], _demand())
    assert list(tmp_path.iterdir()) == []
