"""Read a resume PDF and turn it into structured data.

Everything happens in memory: the PDF bytes come in, a ResumeProfile goes out.
Nothing from the resume is written to disk or to the log, because a resume is personal data.

    profile = parse_resume(pdf_bytes)
    profile.skills       # {"Python": "used", "Docker": "listed", ...}
    profile.job_titles   # ["Data Engineer Intern", ...]

A skill is "used" when it shows up in the experience or projects section, and "listed"
when it only shows up elsewhere (skills list, summary, education or unlabelled text).
"""

import io
import re
import unicodedata
from dataclasses import dataclass, field

from pypdf import PdfReader

from jobmarket.roles import classify_field
from jobmarket.skills import CATALOG, extract_skills
from jobmarket.text import guess_language

SECTION_KEYS = ("experience", "projects", "skills", "education", "summary", "other")

MAX_PAGES = 10
MIN_TEXT_CHARS = 40  # less than this after extraction means a scan or an empty file
FEW_SKILLS = 5


class ResumeReadError(Exception):
    """The PDF could not be read, or it has no text layer."""


@dataclass
class ResumeProfile:
    text: str
    sections: dict[str, str]
    skills: dict[str, str]
    job_titles: list[str]
    language: str
    warnings: list[str] = field(default_factory=list)


# Heading phrases per section. They are compared letters-only, so "IT-Kenntnisse:",
# "TECHNICAL SKILLS" and the small-caps "E XPERIENCE" that LaTeX templates produce all match.
_HEADINGS: dict[str, tuple[str, ...]] = {
    "experience": (
        "experience", "work experience", "professional experience", "relevant experience",
        "employment", "employment history", "work history", "internships", "internship",
        "berufserfahrung", "praxiserfahrung", "berufliche erfahrung", "berufspraxis",
        "beruflicher werdegang", "werdegang", "praktika", "praktikum",
    ),
    "projects": (
        "projects", "project", "personal projects", "academic projects", "selected projects",
        "key projects", "project experience", "projekte", "projekterfahrung", "ausgewählte projekte",
    ),
    "skills": (
        "skills", "technical skills", "tech skills", "core skills", "key skills", "skills and tools",
        "technologies", "tech stack", "tools", "competencies", "kenntnisse", "it-kenntnisse",
        "it kenntnisse", "edv-kenntnisse", "technische kenntnisse", "fachkenntnisse",
        "fähigkeiten", "kompetenzen", "skills und kenntnisse",
    ),
    "education": (
        "education", "academic background", "education and training", "relevant coursework",
        "coursework", "ausbildung", "studium", "bildung", "bildungsweg", "akademischer werdegang",
    ),
    "summary": (
        "summary", "profile", "profil", "professional summary", "about me", "objective",
        "career objective", "über mich", "kurzprofil",
    ),
    # Headings that end the section before them. Their text goes to "other".
    "other": (
        "languages", "language skills", "sprachen", "sprachkenntnisse", "certifications",
        "certificates", "zertifikate", "zertifizierungen", "interests", "hobbies", "interessen",
        "publications", "publikationen", "awards", "achievements", "honors", "auszeichnungen",
        "references", "referenzen", "volunteering", "volunteer experience", "ehrenamt",
        "extracurricular activities", "activities", "leadership", "additional information",
        "sonstiges", "weiterbildung", "certifications and training", "certificates and training",
        "courses", "training", "trainings", "kurse", "schulungen", "zertifikate und weiterbildung",
    ),
}


def _letters(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z]+", "", s.replace("&", "and"))


_HEADING_INDEX = {_letters(h): key for key, phrases in _HEADINGS.items() for h in phrases}
_MAX_HEADING_LEN = 45


def _heading(line: str) -> str | None:
    s = line.strip().strip("•·-–—*#:|").strip()
    if not s or len(s) > _MAX_HEADING_LEN:
        return None
    return _HEADING_INDEX.get(_letters(s))


def split_sections(text: str) -> dict[str, str]:
    """Group lines under the last heading seen. Text before the first heading goes to "other"."""
    parts: dict[str, list[str]] = {k: [] for k in SECTION_KEYS}
    current = "other"
    for line in text.splitlines():
        key = _heading(line)
        if key:
            current = key
            continue
        parts[current].append(line)
    return {k: "\n".join(v).strip() for k, v in parts.items() if "\n".join(v).strip()}


# job titles --------------------------------------------------------------------------------

_TITLE_WORDS = re.compile(
    r"\b(engineer\w*|developer|entwickler\w*|intern|internship|praktikant\w*|werkstudent\w*|"
    r"working\s+student|analyst\w*|scientist|wissenschaftl\w*|consultant|berater\w*|manager|"
    r"architect\w*|architekt\w*|administrator\w*|specialist|spezialist\w*|researcher|"
    r"research\s+assistant|assistant|assistent\w*|lead|programmer|programmierer\w*|designer|"
    r"tester|technician|techniker\w*|trainee|founder|freelance\w*|tutor|informatiker\w*)\b",
    re.I,
)
_MONTHS = (
    r"jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec|januar|februar|märz|maerz|april|mai|"
    r"juni|juli|august|september|oktober|november|dezember|okt|dez"
)
_DATES = re.compile(
    rf"\b(({_MONTHS})\w*\.?\s*)?(\d{{1,2}}[./])?\d{{4}}\b|\b(present|current|now|today|heute|jetzt|aktuell|bis\s+heute)\b",
    re.I,
)
_SPLIT = re.compile(r"\s+[|–—]\s+|\s+-\s+|\s*\|\s*|\s+at\s+|\s+bei\s+|\s*,\s+|\s*@\s*", re.I)
_BULLET = re.compile(r"^\s*[•·▪◦●○■□\-–*]\s*")


def _clean_title(segment: str) -> str:
    s = _DATES.sub(" ", segment)
    s = re.sub(r"\s*[-–—]\s*$|^\s*[-–—]\s*", "", s.strip())
    return " ".join(s.split()).strip(" ,;:()")


def extract_job_titles(experience: str, limit: int = 10) -> list[str]:
    """Best effort: short non-bullet lines in the experience section that look like a role."""
    titles: list[str] = []
    for line in experience.splitlines():
        if not line.strip() or _BULLET.match(line) or len(line) > 120:
            continue
        for segment in _SPLIT.split(line):
            title = _clean_title(segment)
            if not title or len(title) > 60 or len(title.split()) > 7:
                continue
            if _TITLE_WORDS.search(title) or classify_field(title):
                if title.lower() not in (t.lower() for t in titles):
                    titles.append(title)
                break
        if len(titles) >= limit:
            break
    return titles


# skills ------------------------------------------------------------------------------------

_CATALOG_ORDER = {s.name: i for i, s in enumerate(CATALOG)}
_SLASH = re.compile(r"(?<=\w)/(?=\w)")


def _skill_names(text: str) -> list[str]:
    """Catalog skills in the text, in catalog order.

    The extractor's left word boundary does not allow a "/" in front of a skill, so in
    "JavaScript/TypeScript" or "Git/GitHub" only the first name is found. Resumes write
    skills like that a lot, so we also scan a copy with the slashes spaced out and keep both.
    Scanning the original as well keeps patterns that contain a slash, such as "CI/CD".
    """
    names = {s.name for s in extract_skills(text)}
    names |= {s.name for s in extract_skills(_SLASH.sub(" / ", text))}
    return sorted(names, key=_CATALOG_ORDER.__getitem__)


# PDF reading -------------------------------------------------------------------------------


def _open(pdf_bytes: bytes) -> PdfReader:
    if not pdf_bytes:
        raise ResumeReadError("The file is empty.")
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
    except Exception as e:
        raise ResumeReadError("This file could not be read as a PDF.") from e
    if reader.is_encrypted:
        try:
            ok = reader.decrypt("")
        except Exception:
            ok = 0
        if not ok:
            raise ResumeReadError("This PDF is password protected. Please upload a copy without a password.")
    return reader


def _page_text(page) -> tuple[str, int, int]:
    """Return the page text plus how many characters start left and right of the page middle."""
    try:
        width = float(page.mediabox.width) or 1.0
    except Exception:
        width = 1.0
    counts = [0, 0]

    def visit(text, cm, tm, font_dict, font_size):
        n = len(text.strip())
        if not n:
            return
        x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
        counts[x > width * 0.45] += n

    try:
        text = page.extract_text(visitor_text=visit) or ""
    except Exception:
        text = ""
    return text, counts[0], counts[1]


def _tidy(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)  # ligatures like "ﬁ" become "fi"
    text = text.replace(" ", " ")
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)  # words hyphenated across lines
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def parse_resume(pdf_bytes: bytes) -> ResumeProfile:
    reader = _open(pdf_bytes)
    try:
        pages = list(reader.pages)
    except Exception as e:
        raise ResumeReadError("This file could not be read as a PDF.") from e

    warnings: list[str] = []
    if len(pages) > MAX_PAGES:
        warnings.append(f"only the first {MAX_PAGES} of {len(pages)} pages were read")
        pages = pages[:MAX_PAGES]

    chunks, left, right = [], 0, 0
    for page in pages:
        t, l, r = _page_text(page)
        chunks.append(t)
        left, right = left + l, right + r
    text = _tidy("\n".join(chunks))

    if len(re.sub(r"\s", "", text)) < MIN_TEXT_CHARS:
        raise ResumeReadError(
            "No text was found in this PDF. It is probably a scanned image, and OCR is not supported. "
            "Please export the resume as a text PDF from Word, Google Docs or LaTeX."
        )

    if left + right and right / (left + right) > 0.35:
        warnings.append("two-column layout suspected, sections may be mixed up")

    sections = split_sections(text)
    if set(sections) <= {"other"}:
        warnings.append("no section headings found, all skills counted as listed")
    elif not ({"experience", "projects"} & set(sections)):
        warnings.append("no experience or projects section found, all skills counted as listed")

    used = {name for key in ("experience", "projects") for name in _skill_names(sections.get(key, ""))}
    skills = {name: "used" if name in used else "listed" for name in _skill_names(text)}
    if len(skills) < FEW_SKILLS:
        warnings.append(f"few skills found ({len(skills)})")

    titles = extract_job_titles(sections.get("experience", ""))
    if "experience" in sections and not titles:
        warnings.append("no job titles recognised in the experience section")

    return ResumeProfile(
        text=text,
        sections=sections,
        skills=skills,
        job_titles=titles,
        language=guess_language(text),
        warnings=warnings,
    )
