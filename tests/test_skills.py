import pytest

from jobmarket.skills import CATALOG, extract_skills, german_requirement


def names(text):
    return {s.name for s in extract_skills(text)}


@pytest.mark.parametrize(
    "text, skill",
    [
        ("Experience with Apache Spark and Airflow", "Spark"),
        ("PySpark jobs on Databricks", "Spark"),
        ("Erfahrung mit Datenmodellierung", "Data modelling"),
        ("Kenntnisse in maschinellem Lernen", "Machine learning"),
        ("Retrieval-Augmented Generation", "RAG"),
        ("build RAG pipelines", "RAG"),
        ("Go (Golang) services", "Go"),
        ("C++ and Python", "C++"),
        ("CI/CD with GitHub Actions", "CI/CD"),
        ("Azure Data Factory, Snowflake", "Snowflake"),
        ("Datenqualität sicherstellen", "Data quality"),
        ("Vector databases like Qdrant", "Vector databases"),
        ("PostgreSQL", "PostgreSQL"),
        ("Postgres", "PostgreSQL"),
        ("ETL/ELT", "ETL / ELT"),
        ("Power BI dashboards", "Power BI"),
    ],
)
def test_finds_skill(text, skill):
    assert skill in names(text)


@pytest.mark.parametrize(
    "text, skill",
    [
        ("Sparkasse Bremen sucht", "Spark"),
        ("MySQL und NoSQL", "SQL"),
        ("Auftrag und Vertrag", "RAG"),
        ("JavaScript developer", "Java"),
        ("Let's go to the office", "Go"),
        ("Find us on GitHub", "Git"),
        ("Welt der Daten", "ETL / ELT"),
        ("HTML (m/w/d)", "Machine learning"),
    ],
)
def test_no_false_match(text, skill):
    assert skill not in names(text)


def test_catalog_names_unique():
    all_names = [s.name for s in CATALOG]
    assert len(all_names) == len(set(all_names))


@pytest.mark.parametrize(
    "text, lang, expected",
    [
        ("Sehr gute Deutschkenntnisse in Wort und Schrift", "de", "required"),
        ("Fluent German (C1) and English", "en", "required"),
        ("German is a plus", "en", "nice to have"),
        ("English is our working language", "en", "not mentioned"),
        ("Wir bieten ein tolles Team", "de", "required"),
    ],
)
def test_german_requirement(text, lang, expected):
    assert german_requirement(text, lang) == expected
