import pytest

from jobmarket.roles import AI_ML, DATA_ENGINEERING, classify_role, seniority
from jobmarket.text import dedup_key, guess_language, html_to_text, normalize_title


@pytest.mark.parametrize(
    "title, expected",
    [
        ("Principal Data Engineer", DATA_ENGINEERING),
        ("Senior/Staff Data Engineer (x/f/m)", DATA_ENGINEERING),
        ("Senior Engineer, Data Infrastructure", DATA_ENGINEERING),
        ("Data Engineer (m/w/d) Azure", DATA_ENGINEERING),
        ("Analytics Engineer", DATA_ENGINEERING),
        ("Werkstudent Big Data (m/w/d)", DATA_ENGINEERING),
        ("Staff Machine Learning Engineer", AI_ML),
        ("AI Engineer (Agentic)", AI_ML),
        ("Software Engineer, AI Systems (early career)", AI_ML),
        ("Senior Data Scientist, Generative AI", AI_ML),
        ("KI-Entwickler (m/w/d)", AI_ML),
        ("AI Platform Engineer", AI_ML),
        ("Product Manager - Edge AI & Swarming (m/f/d)", None),
        ("AI Marketing Internship", None),
        ("Account Executive, Product Sales Specialist (Unstructured Data) - DACH", None),
        ("Data Privacy Lawyer", None),
        ("AI Commerce Front-end Engineer", None),
        ("Mitarbeiter Support Center (m/w/d)", None),
        ("Market Data Analyst", None),
        ("Fachplaner Elektrotechnik / ELT (m/w/d) Voll- oder Teilzeit", None),
        ("Webdesigner-/Entwickler – WordPress & AI (m/w/d)", None),
        ("DWH Engineer (Schwerpunkt Pentaho)", DATA_ENGINEERING),
        ("AI & Data Platform Engineer (GCP) (all levels)", DATA_ENGINEERING),
    ],
)
def test_classify_role(title, expected):
    assert classify_role(title) == expected


@pytest.mark.parametrize(
    "title, expected",
    [
        ("Senior Data Engineer", "senior"),
        ("Principal Data Engineer", "lead"),
        ("Werkstudent Data Engineering (m/w/d)", "intern"),
        ("Junior ML Engineer", "junior"),
        ("Software Engineer, AI Systems (early career)", "junior"),
        ("Data Engineer", "not stated"),
    ],
)
def test_seniority(title, expected):
    assert seniority(title) == expected


def test_gender_suffix_removed_from_title():
    assert normalize_title("Data Engineer (m/w/d)") == "data engineer"
    assert normalize_title("Data Engineer (f/m/x)") == "data engineer"
    assert normalize_title("Data Engineer m/w/d") == "data engineer"


def test_dedup_key_ignores_legal_form_umlauts_and_gender_tag():
    a = dedup_key("Data Engineer (m/w/d)", "Müller Analytics GmbH", "Munich")
    b = dedup_key("Data Engineer (f/m/x)", "Mueller Analytics", "München")
    assert a == b


def test_html_to_text():
    assert html_to_text("<p>Python &amp; SQL</p><ul><li>dbt</li></ul>") == "Python & SQL\ndbt"


def test_guess_language():
    assert guess_language("Wir suchen eine Person mit Erfahrung in der Datenverarbeitung und Python für unser Team") == "de"
    assert guess_language("We are looking for an engineer with experience in Python and SQL for our team") == "en"
