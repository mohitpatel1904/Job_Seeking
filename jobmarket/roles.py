"""Decide from the title alone whether a posting is a Data Engineering or AI/ML role.

Titles are short and fairly standard, so regexes work well here. Anything that matches
neither family is dropped from the warehouse's `jobs` table (it stays in raw_jobs).
"""

import re

DATA_ENGINEERING = "data_engineering"
AI_ML = "ai_ml"
ROLE_LABELS = {DATA_ENGINEERING: "Data Engineering", AI_ML: "AI / ML Engineering"}

# Roles that mention data or AI but are not engineering jobs.
_EXCLUDE = re.compile(
    r"\b(sales|account\s*(executive|manager)|accountmanager|marketing|recruit\w*|talent|lawyer|legal|"
    r"product\s*(manager|director|owner|marketing)|vertrieb\w*|front-?end|data\s*protection|datenschutz\w*|"
    r"privacy|consultant\s+sales|webdesign\w*|wordpress|design\s+verification|elektrotechnik)\b",
    re.I,
)

_DE = re.compile(
    r"data[\s-]*(engineer\w*|platform|infrastructure|architect\w*|ops|pipeline\w*|warehouse)|"
    r"analytics\s*engineer\w*|\betl\b|\bdwh\b|big\s*data|dateningenieur\w*|datenarchitekt\w*|"
    r"daten[\s-]*engineer\w*|data\s*&\s*analytics\s*engineer\w*|data\s+solutions?\s+architect\w*",
    re.I,
)

_AI_TOPIC = re.compile(
    r"\b(ai|ki|ml|llm|llms|genai|gen\s*ai|nlp|mlops|machine\s*learning|maschinelles\s*lernen|deep\s*learning|"
    r"computer\s*vision|künstliche\s*intelligenz|artificial\s*intelligence|generative)\b",
    re.I,
)
_ENGINEERING_JOB = re.compile(
    r"\b(engineer\w*|entwickler\w*|developer|architect\w*|scientist|specialist|researcher|ingenieur\w*)\b", re.I
)
_SCIENTIST = re.compile(r"\b(data|applied|research)\s*scien\w*|\bapplied\s+(ai|ml)\b|\bmember\s+of\s+technical\s+staff\b", re.I)


def classify_role(title: str | None) -> str | None:
    t = title or ""
    if _EXCLUDE.search(t):
        return None
    if _DE.search(t):
        return DATA_ENGINEERING
    if _SCIENTIST.search(t) or (_AI_TOPIC.search(t) and _ENGINEERING_JOB.search(t)):
        return AI_ML
    return None


_SENIORITY = [
    ("intern", re.compile(r"\b(intern|internship|praktik\w*|werkstudent\w*|working\s*student|studentische|thesis|abschlussarbeit)\b", re.I)),
    ("junior", re.compile(r"\b(junior|jr\.?|entry|early\s*career|graduate|berufseinst\w*|trainee\w*)\b", re.I)),
    ("lead", re.compile(r"\b(lead|principal|staff|head|director|chief|leiter\w*|teamlead\w*)\b", re.I)),
    ("senior", re.compile(r"\b(senior|sr\.?)\b", re.I)),
]


def seniority(title: str | None) -> str:
    for label, rx in _SENIORITY:
        if rx.search(title or ""):
            return label
    return "not stated"
