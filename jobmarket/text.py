"""Text cleanup used for skill extraction and for building deduplication keys."""

import html
import re
import unicodedata

_BLOCK_TAGS = re.compile(r"<\s*(br|/p|/li|/h\d|/div|/ul|/ol)[^>]*>", re.I)
_TAGS = re.compile(r"<[^>]+>")
_SPACES = re.compile(r"[ \t\r\f\v ]+")

# "(m/w/d)", "(f/m/x)", "m/w/d" and friends that German postings add to every title
_GENDER = re.compile(r"\(\s*[mwfdxi*]{1,2}(\s*[/|,]\s*[mwfdxi*]{1,2}){1,3}\s*\)|\b[mwfdx](/[mwfdx]){1,3}\b", re.I)

_LEGAL_SUFFIX = re.compile(
    r"\b(gmbh\s*&\s*co\.?\s*kg|gmbh|mbh|ag|se|kg|kgaa|ug|e\.?v\.?|ltd\.?|inc\.?|llc|co\.?|corp\.?|plc|bv|sarl)\b"
)

_CITY_ALIASES = {
    "munich": "muenchen",
    "cologne": "koeln",
    "nuremberg": "nuernberg",
    "frankfurt am main": "frankfurt",
    "frankfurt/main": "frankfurt",
    "hanover": "hannover",
    "dusseldorf": "duesseldorf",
}


def html_to_text(s: str | None) -> str:
    if not s:
        return ""
    s = _BLOCK_TAGS.sub("\n", s)
    s = _TAGS.sub(" ", s)
    s = html.unescape(s)
    s = _SPACES.sub(" ", s)
    s = re.sub(r"\s*\n\s*", "\n", s)
    return s.strip()


def _fold(s: str) -> str:
    """Lowercase and spell umlauts the German way (ü -> ue) so both spellings meet."""
    s = s.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c))


def _squash(s: str) -> str:
    s = re.sub(r"[^a-z0-9+#]+", " ", s)
    return " ".join(s.split())


def normalize_title(title: str | None) -> str:
    t = _GENDER.sub(" ", title or "")
    return _squash(_fold(t))


def normalize_company(company: str | None) -> str:
    c = _fold(company or "")
    c = _LEGAL_SUFFIX.sub(" ", c)
    return _squash(c)


def normalize_location(location: str | None) -> str:
    loc = _fold(location or "").strip()
    loc = _CITY_ALIASES.get(loc, loc)
    return _squash(loc)


def dedup_key(title: str | None, company: str | None, location: str | None) -> str:
    """Two postings with the same key are treated as one job, even if the source gave them different ids."""
    return "|".join((normalize_company(company), normalize_title(title), normalize_location(location)))


_DE_WORDS = {"und", "der", "die", "das", "mit", "für", "fuer", "wir", "sie", "ist", "eine", "ein", "bei", "auf", "zu", "von", "ihre", "unsere", "oder"}
_EN_WORDS = {"and", "the", "with", "for", "we", "you", "is", "a", "an", "at", "on", "to", "of", "your", "our", "or", "are"}


def guess_language(text: str) -> str:
    """Very rough 'de' / 'en' guess from stopword counts. Good enough to split postings into two piles."""
    words = re.findall(r"[a-zäöüß]+", text.lower())
    de = sum(w in _DE_WORDS for w in words)
    en = sum(w in _EN_WORDS for w in words)
    if de == en == 0:
        return "unknown"
    return "de" if de > en else "en"
