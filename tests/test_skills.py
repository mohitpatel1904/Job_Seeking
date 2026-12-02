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


# ---- phase 2 skills: one or two real phrases per field, then the traps ----

@pytest.mark.parametrize(
    "text, skill",
    [
        ("Frontend mit React und TypeScript", "React"),
        ("Frontend mit React und TypeScript", "TypeScript"),
        ("ReactJS, Next.js", "Next.js"),
        ("Angular 17", "Angular"),
        ("Vue.js oder Nuxt", "Vue"),
        ("HTML5, CSS3 und Tailwind", "HTML / CSS"),
        ("Node.js und NestJS", "Node.js"),
        ("Java mit Spring Boot", "Spring"),
        ("C# und ASP.NET Core", ".NET"),
        ("C# und ASP.NET Core", "C#"),
        ("Embedded C und C++", "C"),
        ("Kenntnisse in C/C++", "C"),
        ("iOS apps in SwiftUI", "Swift"),
        ("Swift and Kotlin", "Swift"),
        ("Flutter oder React Native", "Flutter"),
        ("Active Directory und Entra ID", "Active Directory / Entra ID"),
        ("Administration von Microsoft 365 und Exchange Online", "Microsoft 365"),
        ("VMware vSphere und Hyper-V", "Virtualization"),
        ("1st- und 2nd-Level Support", "IT support"),
        ("TCP/IP, DNS, DHCP und VPN", "Networking"),
        ("Fachinformatiker für Systemintegration", "Fachinformatiker"),
        ("Erfahrung mit SAP S/4HANA", "SAP S/4HANA"),
        ("ABAP OO und CDS Views", "ABAP"),
        ("Modul SAP FI/CO", "SAP FI/CO"),
        ("Splunk oder Microsoft Sentinel", "SIEM"),
        ("ISO 27001 und BSI IT-Grundschutz", "ISO 27001 / ISMS"),
        ("ISO 27001 und BSI IT-Grundschutz", "Security compliance"),
        ("penetration testing and red teaming", "Penetration testing"),
        ("Testautomatisierung mit Playwright", "Test automation"),
        ("Testautomatisierung mit Playwright", "Playwright"),
        ("Testfälle erstellen", "Manual testing"),
        ("ISTQB Foundation", "ISTQB"),
        ("SPS-Programmierung mit TIA Portal", "PLC / Siemens TIA"),
        ("PROFINET und OPC UA", "Industrial communication"),
        ("ROS 2 and Gazebo", "ROS"),
        ("Studium der Elektrotechnik", "Electrical engineering"),
        ("Figma prototypes and user research", "Figma"),
        ("Figma prototypes and user research", "User research"),
        ("sehr gute Excel-Kenntnisse", "Excel"),
        ("Arbeit mit Scrum und Jira", "Agile / Scrum"),
        ("Python, R und SQL", "R"),
        ("Microservices und Kafka", "Microservices"),
    ],
)
def test_finds_phase2_skill(text, skill):
    assert skill in names(text)


@pytest.mark.parametrize(
    "text, skill",
    [
        ("You react quickly to customer needs", "React"),
        ("React to incidents in time", "React"),
        ("SWIFT payments and SEPA", "Swift"),
        ("a swift onboarding", "Swift"),
        ("Start in spring 2027", "Spring"),
        ("Spring semester internship", "Spring"),
        ("You excel at communication", "Excel"),
        ("excellent English", "Excel"),
        ("Node.js developer", "JavaScript"),
        ("Visit us at Expo Real", "React Native"),
        ("you will be embedded in our product team", "Embedded systems"),
        ("data manipulation in pandas", "Robotics"),
        ("Carla from HR will call you", "Simulation"),
        ("You are the backup for your colleague", "Backup / recovery"),
        ("reporting to the CTO", "Reporting / dashboards"),
        ("SOC 2 audit", "SOC"),
        ("Rust and Go", "R"),
        ("maintenance windows at night", "Windows"),
    ],
)
def test_no_false_match_phase2(text, skill):
    assert skill not in names(text)


def test_catalog_has_skills_for_every_field_family():
    categories = {s.category for s in CATALOG}
    for needed in ["Frontend", "Backend", "Mobile", "IT systems", "SAP / ERP", "Security", "Testing", "Embedded", "Design", "Analytics"]:
        assert needed in categories


@pytest.mark.parametrize(
    "text, skill",
    [
        ("Accessibility and Candidate Notices", "Accessibility"),
        ("tu prompts plus vite que ton ombre", "Frontend build tools"),
        ("manual dims, cert packs", "Incident response"),
    ],
)
def test_no_false_match_found_in_spot_check(text, skill):
    # each of these came from a real posting during the phase 2 spot check
    assert skill not in names(text)


def test_accessibility_still_found():
    assert "Accessibility" in names("Web accessibility nach WCAG 2.1")
