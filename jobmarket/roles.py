"""Sort a posting into a tech field from its title alone.

Titles are short and fairly standard, so ordered regex rules work well. The first rule
that matches wins, so the order below matters: specific fields come before general ones
(for example "Fullstack Developer (SAP)" is fullstack, not SAP, and "DevOps/ML Engineer"
is AI/ML, not DevOps). Titles that match no field return None and stay out of the
`jobs` table (they remain in raw_jobs).

tests/data/labelled_titles.csv holds hand-labelled titles; tests/test_roles.py measures
accuracy against them.
"""

import re

BACKEND = "backend"
FRONTEND = "frontend"
FULLSTACK = "fullstack"
MOBILE = "mobile"
DEVOPS_CLOUD = "devops_cloud"
DATA_ANALYST = "data_analyst"
DATA_SCIENTIST = "data_scientist"
DATA_ENGINEERING = "data_engineering"
AI_ML = "ai_ml"
QA_TEST = "qa_test"
SECURITY = "security"
EMBEDDED_ROBOTICS = "embedded_robotics"
SAP_ERP = "sap_erp"
IT_SYSTEMS = "it_systems"
SOLUTIONS_ENGINEERING = "solutions_engineering"
UI_UX = "ui_ux"
SOFTWARE_GENERAL = "software_general"

FIELD_LABELS = {
    BACKEND: "Backend Developer",
    FRONTEND: "Frontend Developer",
    FULLSTACK: "Full-stack Developer",
    MOBILE: "Mobile Developer",
    DEVOPS_CLOUD: "DevOps / Cloud / Platform",
    DATA_ANALYST: "Data Analyst / BI",
    DATA_SCIENTIST: "Data Scientist",
    DATA_ENGINEERING: "Data Engineer",
    AI_ML: "AI / ML Engineer",
    QA_TEST: "QA / Test Engineer",
    SECURITY: "IT Security",
    EMBEDDED_ROBOTICS: "Embedded, Robotics & Automation",
    SAP_ERP: "SAP / ERP",
    IT_SYSTEMS: "IT Systems, Network & Support",
    SOLUTIONS_ENGINEERING: "Solutions / Forward-Deployed Engineer",
    UI_UX: "UI / UX Design",
    SOFTWARE_GENERAL: "Software Engineer (general)",
}
FIELDS = list(FIELD_LABELS)
ROLE_LABELS = FIELD_LABELS  # older name, used by the dashboard


def _rx(pattern: str) -> re.Pattern:
    return re.compile(pattern, re.I)


# Checked before the exclusions: a CISO is a security role even though "chief" is excluded.
_SECURITY = _rx(
    r"\b(it[\s-]?)?security\b|\bcyber\w*|pentest\w*|penetration\s*test\w*|\bciso\b|informationssicherheit|"
    r"it-sicherheit|\bsoc\s+(analyst|engineer)|\bsiem\b|\biam\s+(engineer|specialist)"
)

# Business, sales, legal and management titles that mention tech words but are not tech jobs.
_EXCLUDE = _rx(
    r"\b(sales(?!\s*engineer)|account\s*(executive|manager)|accountmanager|marketing|recruit\w*|talent|lawyer|legal|counsel|"
    r"product\s*(manager|director|owner|marketing)|vertrieb\w*|data\s*protection|datenschutz\w*|privacy|"
    r"business\s*develop\w*|engineering\s*manager|director|vice\s*president|vp|head\s+of|chief|cto|founders?\s+associate|"
    r"delivery\s+manager|project\s*manager|projectmanager|projektleiter\w*|projektmanager\w*|webdesign\w*|wordpress|"
    r"design\s+verification|elektrotechnik|filialleiter\w*|consultant\s+sales)\b"
)

_DATA_ENGINEERING = _rx(
    r"data[\s-]*(engineer\w*|platform|infrastructure|architect\w*|ops|pipeline\w*|warehous\w*)|"
    r"analytics\s*engineer\w*|\betl\b|\bdwh\b|\bedw\b|big\s*data|dateningenieur\w*|datenarchitekt\w*|"
    r"daten[\s-]*engineer\w*|data\s*&\s*(analytics|ai)\s*engineer\w*|data\s+solutions?\s+architect\w*|data\s+governance"
)
_DATA_SCIENTIST = _rx(r"\bdata\s*scien\w*|predictive\s+model\w*|prediction\s+model\w*|statistician|statistiker\w*")

# AI / ML: an AI word close to a job word, in either order ("ML Engineer", "Engineer - AI Tutor").
_AI_WORD = r"(ai|ki|ml|llm|llms|genai|gen\s*ai|nlp|mlops|machine\s*learning|maschinelles\s*lernen|deep\s*learning|computer\s*vision|künstliche\s*intelligenz|artificial\s*intelligence|generative\s*ai|generative)"
_JOB_WORD = r"(engineer\w*|entwickler\w*|developer|architect\w*|scientist|specialist|researcher|\w*ingenieur\w*|expert\w*)"
_AI_ML = _rx(
    rf"\b{_AI_WORD}\b[^,;|()]{{0,30}}?{_JOB_WORD}|\b{_JOB_WORD}\b\s*[,(–—-]+\s*(\w+\s+){{0,1}}{_AI_WORD}\b|"
    r"\b(applied|research)\s*scien\w*|\bapplied\s+(ai|ml)\b|member\s+of\s+technical\s+staff|\bml\s*ops\b"
)

_DATA_ANALYST = _rx(
    r"data\s*analy\w*|datenanaly\w*|\bbi\s*(analyst|developer|entwickler|engineer|consultant|specialist)|"
    r"business\s+intelligence|web\s+analyst|reporting\s+(analyst|specialist)|analytics\s+(specialist|manager|analyst)|"
    r"power\s?bi|tableau|daten-?\s*und\s*prozessanaly\w*|\bdata\s+specialist|product\s+analyst|marketing\s+analyst"
)

_FULLSTACK = _rx(r"full[\s-]?stack")
_FRONTEND = _rx(r"front[\s-]?end|\b(react|angular|vue(\.js)?|svelte)\b(?!\s*native)|ui\s+(developer|engineer|entwickler)|web\s*entwickl\w*|web\s+(developer|engineer)")
_MOBILE = _rx(r"\bios\b|android|mobile\s*(app\s*)?(developer|engineer|entwickl\w*)|flutter|react\s+native|\bswift\b|app[\s-]?entwickl\w*|\bapp\s+developer")
_SAP_ERP = _rx(r"\bsap\b|\babap\b|s/4\s?hana|\berp\b|dynamics\s*365|navision|salesforce\s+(developer|engineer|admin\w*|architect)|odoo")
_EMBEDDED = _rx(
    r"embedded|firmware|robot\w*|\bsps\b|\bplc\b|twincat|mikrocontroller|microcontroller|\bfpga\b|funkprotokoll\w*|"
    r"autosar|steuerungs?(software|technik|entwickl\w*)|automatisierungstechnik\w*|\bros2?\b|"
    r"flight\s+software|avionics|avionik|\bgnc\b"
)
# "Flight Test Engineer" and hardware test technicians are not software QA.
_QA_NOT = _rx(r"flight\s+test|test\s+technician|test\s+pilot|prüf\w*|\bhil\b|crash\s*test")
_QA_TEST = _rx(
    r"\bqa\b|quality\s+assurance|\bsdet\b|\btest\w*\s*(engineer\w*|automation|manager|analyst|entwickler\w*|ingenieur\w*|lead)|"
    r"testautomat\w*|software\s*test\w*|softwaretest\w*|\btester\b|quality\s+engineer\w*|testmanager\w*"
)
_DEVOPS = _rx(
    r"devops|devsecops|\bsre\b|site\s+reliability|cloud\s*(engineer\w*|architect\w*|platform|infrastructure|ops|developer|entwickl\w*)|"
    r"platform\s+engineer\w*|kubernetes|infrastructure\s+engineer\w*|infrastruktur\w*\s*(engineer|ingenieur|architekt)|gitops|"
    r"build\s+engineer|release\s+engineer"
)
_IT_SYSTEMS = _rx(
    r"system\s*administr\w*|systemadministr\w*|sysadmin|netzwerk\w*|network\s*(engineer|administrator|admin|specialist|architect)|"
    r"it[\s-]*support|support\s+(specialist|engineer)|service\s*desk|helpdesk|it[\s-]*system\w*|fachinformatiker|"
    r"systemintegration|\bjira\b|atlassian|\bm365\b|microsoft\s*365|active\s+directory|entra\s+id|datacenter\s+technician|"
    r"rechenzentrum|it[\s-]*techniker|\bworkplace\b|\bbackup\b|it[\s-]*consultant|it[\s-]*integration|it[\s-]*administrat\w*|"
    r"system\s*engineer|systembetreuer\w*|client\s*management|\bit[\s-]+(infrastructure|infrastruktur|operations|betrieb|allrounder)|"
    r"support\s+it\b"
)
_SOLUTIONS = _rx(
    r"forward[\s-]+deployed|solutions?\s+(engineer\w*|architect\w*)|sales\s*engineer\w*|pre-?sales|customer\s+engineer|"
    r"technical\s+account\s+manager|implementation\s+engineer"
)
_UI_UX = _rx(r"\bux\b|\bui\s*/|/\s*ui\b|user\s+experience|product\s+designer|interaction\s+design\w*|design\s+research\w*|usability|ux[\s-]?designer")
_BACKEND = _rx(
    r"back[\s-]?end|\bjava\b(?!\s*script)|\.net\b|\bc#|golang|\bgo\s+(engineer|developer)|\(go\)|node\.?js|\bphp\b|\bruby\b|"
    r"\bspring\b|\bpython\s*(developer|engineer|entwickler)|software\s+engineer\w*\s*[-–(,/]+\s*(python|java|kotlin|scala|go|c\+\+)|"
    r"python\s*/|event\s+streaming|\bapi\s+(developer|engineer)|microservice\w*"
)
_SOFTWARE_GENERAL = _rx(
    r"software\s*(engineer\w*|developer|architect\w*|entwickl\w*|development)|softwareentwickl\w*|softwarearchitekt\w*|"
    r"anwendungsentwickl\w*|applikationsentwickl\w*|\bprogrammierer\w*|\bentwickler\w*\s*\(|informatiker\w*\s*(efz|fachrichtung)|"
    r"graphics\s+engineer|game\s+(developer|programmer)|product\s+engineer\b|compiler\s+engineer|^\s*entwickler\b"
)

# Role nouns that should win over an "AI" in the same title:
# "Forward Deployed AI Engineer" is a forward-deployed role, "SRE - AI Assisted Platform" is SRE.
# MLOps and "DevOps/ML" stay AI/ML, so they are checked first.
_AI_OPS = _rx(r"\bml\s*ops\b|devops\s*/\s*ml\b|ml\s*/\s*devops")
_ROLE_NOUN_FIRST = [
    (SOLUTIONS_ENGINEERING, _rx(r"forward[\s-]+deployed")),
    (DEVOPS_CLOUD, _rx(r"devops|devsecops|\bsre\b|site\s+reliability")),
]

# Order matters: the first match wins.
_RULES: list[tuple[str, re.Pattern]] = [
    (DATA_ENGINEERING, _DATA_ENGINEERING),
    (DATA_SCIENTIST, _DATA_SCIENTIST),
    (QA_TEST, _QA_TEST),
    (AI_ML, _AI_ML),
    (DATA_ANALYST, _DATA_ANALYST),
    (FULLSTACK, _FULLSTACK),
    (FRONTEND, _FRONTEND),
    (MOBILE, _MOBILE),
    (SAP_ERP, _SAP_ERP),
    (EMBEDDED_ROBOTICS, _EMBEDDED),
    (DEVOPS_CLOUD, _DEVOPS),
    (IT_SYSTEMS, _IT_SYSTEMS),
    (SOLUTIONS_ENGINEERING, _SOLUTIONS),
    (UI_UX, _UI_UX),
    (BACKEND, _BACKEND),
    (SOFTWARE_GENERAL, _SOFTWARE_GENERAL),
]


def classify_field(title: str | None) -> str | None:
    t = title or ""
    if _SECURITY.search(t) and not _rx(r"arbeitssicherheit|flight\s+safety").search(t):
        return SECURITY
    if _EXCLUDE.search(t):
        return None
    if _AI_OPS.search(t):
        return AI_ML
    for field, rx in _ROLE_NOUN_FIRST:
        if rx.search(t):
            return field
    for field, rx in _RULES:
        if field == QA_TEST and _QA_NOT.search(t):
            continue
        if rx.search(t):
            return field
    return None


classify_role = classify_field  # older name, used elsewhere in the project


_SENIORITY = [
    ("intern", _rx(r"\b(intern|internship|praktik\w*|pflichtpraktikum|werkstudent\w*|working\s*student|studentische|thesis|abschlussarbeit|umschulung|ausbildung|duales\s+studium|lehrstelle|stage)\b")),
    ("junior", _rx(r"\b(junior|jr\.?|entry|early\s*career|graduate|berufseinst\w*|trainee\w*|associate)\b")),
    ("lead", _rx(r"\b(lead|principal|staff|head|director|chief|leiter\w*|teamlead\w*|architect\w*|architekt\w*)\b")),
    ("senior", _rx(r"\b(senior|sr\.?)\b")),
]


def seniority(title: str | None) -> str:
    for label, rx in _SENIORITY:
        if rx.search(title or ""):
            return label
    return "not stated"
