import pytest

fpdf = pytest.importorskip("fpdf")

from jobmarket.resume import (  # noqa: E402
    ResumeProfile,
    ResumeReadError,
    extract_job_titles,
    parse_resume,
    split_sections,
)
from jobmarket.skills import CATALOG  # noqa: E402

CATALOG_NAMES = {s.name for s in CATALOG}


def make_pdf(lines: list[str], password: str | None = None) -> bytes:
    pdf = fpdf.FPDF()
    if password:
        pdf.set_encryption(owner_password="owner", user_password=password)
    pdf.add_page()
    pdf.set_font("Helvetica", size=10)
    for line in lines:
        pdf.cell(0, 5, line, new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def make_two_column_pdf(left: list[str], right: list[str]) -> bytes:
    pdf = fpdf.FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=10)
    for i, line in enumerate(left):
        pdf.set_xy(10, 20 + i * 5)
        pdf.cell(85, 5, line)
    for i, line in enumerate(right):
        pdf.set_xy(110, 20 + i * 5)
        pdf.cell(85, 5, line)
    return bytes(pdf.output())


ENGLISH = [
    "Jane Doe",
    "jane@example.com | Berlin",
    "SUMMARY",
    "Data engineer who likes clean pipelines and tidy warehouses.",
    "WORK EXPERIENCE",
    "Data Engineer Intern | Acme GmbH | Jun 2023 - Present",
    "- Built Airflow DAGs loading data into Snowflake with Python and SQL",
    "- Containerised jobs with Docker",
    "Working Student Software Developer, Beta AG, 2021 - 2022",
    "- Wrote REST endpoints in Java",
    "Projects:",
    "Job market dashboard",
    "- Streamlit app on top of DuckDB and dbt",
    "Technical Skills",
    "Languages: Python, SQL, Java",
    "Tools: Docker, Kubernetes, Terraform, Git",
    "Education",
    "B.Sc. Computer Science, TU Somewhere, 2019 - 2023",
]

GERMAN = [
    "Max Mustermann",
    "Profil",
    "Ich bin Backend-Entwickler mit Erfahrung in der Entwicklung von Webanwendungen und der Arbeit im Team.",
    "BERUFSERFAHRUNG",
    "Werkstudent Softwareentwicklung bei Muster GmbH, 2022 - heute",
    "- Entwicklung von REST-APIs mit Python und PostgreSQL",
    "- Bereitstellung mit Docker und Kubernetes auf der Azure Cloud",
    "Projekte",
    "- Datenpipeline mit Airflow und dbt für die Analyse von Stellenanzeigen",
    "IT-Kenntnisse:",
    "Python, Java, SQL, Git, Linux, Terraform",
    "Ausbildung",
    "B.Sc. Informatik, Universität Musterstadt",
]


@pytest.fixture(scope="module")
def english() -> ResumeProfile:
    return parse_resume(make_pdf(ENGLISH))


@pytest.fixture(scope="module")
def german() -> ResumeProfile:
    return parse_resume(make_pdf(GERMAN))


def test_english_sections(english):
    assert set(english.sections) <= {"experience", "projects", "skills", "education", "summary", "other"}
    assert {"experience", "projects", "skills", "education", "summary"} <= set(english.sections)
    assert "Airflow" in english.sections["experience"]
    assert "Jane Doe" in english.sections["other"]
    assert english.language == "en"


def test_english_skill_evidence(english):
    assert set(english.skills) <= CATALOG_NAMES
    for name in ("Airflow", "Snowflake", "Python", "SQL", "Docker", "Java", "DuckDB", "dbt"):
        assert english.skills[name] == "used", name
    for name in ("Kubernetes", "Terraform", "Git"):
        assert english.skills[name] == "listed", name


def test_english_job_titles(english):
    assert english.job_titles[:2] == ["Data Engineer Intern", "Working Student Software Developer"]


def test_german_resume(german):
    assert german.language == "de"
    assert {"summary", "experience", "projects", "skills", "education"} <= set(german.sections)
    assert german.skills["PostgreSQL"] == "used"
    assert german.skills["Airflow"] == "used"
    assert german.skills["Kubernetes"] == "used"
    assert german.skills["Terraform"] == "listed"
    assert german.skills["Linux"] == "listed"
    assert german.job_titles == ["Werkstudent Softwareentwicklung"]


def test_skills_only_in_skills_section():
    profile = parse_resume(make_pdf([
        "Alex Example",
        "Experience",
        "Sales Assistant, Corner Shop, 2020 - 2022",
        "- Helped customers and ran the till",
        "Skills",
        "Python, SQL, Docker, Kubernetes, Tableau, Excel",
    ]))
    assert profile.skills
    assert set(profile.skills.values()) == {"listed"}
    assert profile.job_titles == ["Sales Assistant"]


def test_no_headings_warns():
    profile = parse_resume(make_pdf(["I know Python and SQL and have used them for a few years at work."]))
    assert set(profile.sections) == {"other"}
    assert profile.skills == {"Python": "listed", "SQL": "listed"}
    assert any("no section headings" in w for w in profile.warnings)
    assert any("few skills" in w for w in profile.warnings)


def test_two_column_warning():
    left = ["Skills", "Python", "SQL", "Docker", "Git", "Linux", "Education", "B.Sc. Informatics"]
    right = [
        "Experience",
        "Backend Developer, Foo GmbH, 2021 - 2023",
        "- Built services in Python with PostgreSQL and Redis",
        "- Wrote tests and ran them in GitHub Actions",
        "Projects",
        "- Chat app with React and Node.js",
    ]
    profile = parse_resume(make_two_column_pdf(left, right))
    assert any("two-column" in w for w in profile.warnings)


def test_one_column_has_no_two_column_warning(english):
    assert not any("two-column" in w for w in english.warnings)


def test_empty_pdf_raises():
    pdf = fpdf.FPDF()
    pdf.add_page()
    pdf.rect(20, 20, 100, 100, style="F")  # an image-like page with no text layer
    with pytest.raises(ResumeReadError, match="OCR is not supported"):
        parse_resume(bytes(pdf.output()))


@pytest.mark.parametrize("data", [b"", b"hello, this is not a pdf", b"%PDF-1.4 broken"])
def test_non_pdf_raises(data):
    with pytest.raises(ResumeReadError):
        parse_resume(data)


def test_encrypted_pdf_raises():
    data = make_pdf(ENGLISH, password="secret")
    with pytest.raises(ResumeReadError, match="password"):
        parse_resume(data)


@pytest.mark.parametrize(
    "heading, key",
    [
        ("EXPERIENCE", "experience"),
        ("Work Experience:", "experience"),
        ("Praxiserfahrung", "experience"),
        ("E XPERIENCE", "experience"),
        ("PROJECTS", "projects"),
        ("Kenntnisse", "skills"),
        ("IT-Kenntnisse:", "skills"),
        ("Studium", "education"),
        ("Profile", "summary"),
    ],
)
def test_heading_variants(heading, key):
    sections = split_sections(f"{heading}\nsome text")
    assert sections == {key: "some text"}


def test_slash_joined_skills_are_both_found():
    profile = parse_resume(make_pdf([
        "Projects",
        "- Web shop in JavaScript/TypeScript with CI/CD, code kept in Git/GitHub",
        "Skills",
        "Python, SQL, Docker",
    ]))
    for name in ("JavaScript", "TypeScript", "CI/CD", "Git"):
        assert profile.skills[name] == "used", name


def test_certifications_heading_ends_projects():
    sections = split_sections("Projects\nA chat bot\nCertifications & Training\nAWS course")
    assert sections == {"projects": "A chat bot", "other": "AWS course"}


def test_skill_line_with_colon_is_not_a_heading():
    sections = split_sections("Skills\nLanguages: Python, SQL\nTools: Git")
    assert sections == {"skills": "Languages: Python, SQL\nTools: Git"}


def test_job_titles_skip_bullets_and_dates():
    text = "Junior Data Analyst at Foo AG (Jan 2022 - Dec 2023)\n- Built dashboards as an analyst\nFoo AG"
    assert extract_job_titles(text) == ["Junior Data Analyst"]
