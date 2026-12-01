"""Python part of the transformation: parse payloads, classify roles, extract skills.

Called by the dbt Python model `int_postings_enriched`. Everything that is easier in SQL
(deduplication, unnesting skills, daily counts) happens in the dbt SQL models after it.
"""

import json

import pandas as pd

from .geo import guess_country
from .roles import classify_role, seniority
from .skills import extract_skills, german_requirement
from .sources import get_source
from .text import dedup_key, guess_language, html_to_text

COLUMNS = [
    "source", "source_id", "title", "company", "location", "country", "remote", "url", "posted_at",
    "first_seen", "last_seen", "days_seen", "role", "seniority", "language", "german", "n_skills",
    "skills_json", "dedup_key", "description",
]


def enrich_postings(stg: pd.DataFrame) -> pd.DataFrame:
    """stg has one row per posting: source, source_id, first_seen, last_seen, days_seen, payload."""
    sources = {}
    rows = []
    for r in stg.itertuples(index=False):
        src = sources.get(r.source) or sources.setdefault(r.source, get_source(r.source))
        payload = r.payload if isinstance(r.payload, dict) else json.loads(r.payload)
        p = src.parse(payload)
        role = classify_role(p.title)
        if role is None:
            continue
        text = html_to_text(p.description_html)
        lang = guess_language(text)
        skills = extract_skills(f"{p.title}\n{text}\n{' '.join(p.tags)}")
        rows.append((
            r.source, r.source_id, p.title, p.company, p.location, guess_country(p.location), p.remote, p.url,
            p.posted_at, r.first_seen, r.last_seen, r.days_seen, role, seniority(p.title), lang,
            german_requirement(text, lang), len(skills),
            json.dumps([{"skill": s.name, "category": s.category} for s in skills]),
            dedup_key(p.title, p.company, p.location), text,
        ))
    df = pd.DataFrame(rows, columns=COLUMNS)
    for col in ("posted_at", "first_seen", "last_seen"):
        df[col] = pd.to_datetime(df[col])
    df["remote"] = df["remote"].astype("boolean")
    df["days_seen"] = df["days_seen"].astype("int64")
    df["n_skills"] = df["n_skills"].astype("int64")
    return df
