"""Find the live job postings that fit one resume best.

Input is a parsed resume (any object with `.skills: dict[str, str]`, skill name -> "used"
or "listed") and the `jobs` and `job_skills` marts as pandas frames.

    matches = match_jobs(profile, jobs, job_skills, role="backend", top_n=10)

Only live postings take part: not a duplicate, and seen in the last `live_days` days
(counted back from the newest `last_seen` in the frame, so an old snapshot still works).

Each skill gets a weight from how many of those postings ask for it. A skill that almost
every posting asks for (Git, SQL, English) gets a low weight, a skill that few postings ask
for (Kafka, Terraform) gets a high one. This is the IDF idea from text search. The score
of a posting is the weight of its skills the person has, divided by the weight of all its
skills. A skill the person used in a job or project counts fully, a skill that only shows
up in a skills list counts half.

Postings with very few skills are pulled down: a posting with fewer than FEW_SKILLS skills
is scored as if it also asked for the missing number of average skills that the person
does not have. So a posting that asks only for Python cannot score 1.0 just because the
person knows Python, and a posting that asks only for Git and SQL ends up near the bottom.

Everything is deterministic: same input, same output, ties broken by source_id.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import pandas as pd

EVIDENCE_WEIGHT = {"used": 1.0, "listed": 0.5}
LISTED_WEIGHT = EVIDENCE_WEIGHT["listed"]  # used for any evidence label we do not know

# A posting with fewer than FEW_SKILLS skills gets (FEW_SKILLS - n) extra unmatched skills of
# average weight in the denominator. About one posting in five in the live data has three
# skills or fewer; without this, a posting that only asks for Git and SQL beat real Java
# backend postings for a Java backend resume.
FEW_SKILLS = 4

N_REASON_SKILLS = 3


@dataclass
class JobMatch:
    source: str
    source_id: str
    title: str
    company: str | None
    location: str | None
    url: str | None
    role: str | None
    seniority: str | None
    german: str | None
    remote: bool | None
    score: float
    matched_skills: list[str] = field(default_factory=list)
    missing_skills: list[str] = field(default_factory=list)
    reason: str = ""


def _clean(value):
    """NaN, NaT and pandas NA become None, numpy scalars become plain Python values."""
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return value.item() if hasattr(value, "item") else value


def _live_jobs(jobs: pd.DataFrame, role: str | None, live_days: int) -> pd.DataFrame:
    if jobs is None or jobs.empty:
        return pd.DataFrame(columns=["source", "source_id"])
    df = jobs.copy()
    if "is_duplicate" in df.columns:
        df = df[~df["is_duplicate"].fillna(False).astype(bool)]
    if "last_seen" in df.columns:
        last_seen = pd.to_datetime(jobs["last_seen"])
        newest = last_seen.max()
        if pd.notna(newest):
            cutoff = newest - pd.Timedelta(days=live_days)
            df = df[pd.to_datetime(df["last_seen"]) >= cutoff]
    if role is not None:
        df = df[df["role"] == role]
    return df


def _posting_skills(job_skills: pd.DataFrame, live: pd.DataFrame) -> dict[tuple[str, str], list[str]]:
    """(source, source_id) -> sorted unique skills, for the live postings only."""
    if job_skills is None or job_skills.empty or live.empty:
        return {}
    keys = live[["source", "source_id"]].astype(str).drop_duplicates()
    js = job_skills[["source", "source_id", "skill"]].dropna().astype(str)
    js = js.merge(keys, on=["source", "source_id"], how="inner").drop_duplicates()
    out: dict[tuple[str, str], list[str]] = {}
    for (source, source_id), group in js.groupby(["source", "source_id"], sort=True):
        out[(source, source_id)] = sorted(group["skill"].unique())
    return out


def _idf(skills_by_posting: dict[tuple[str, str], list[str]]) -> tuple[dict[str, float], float]:
    """Smoothed IDF: log((1 + N) / (1 + df)) + 1. A skill in every posting gets 1, a skill
    in one posting out of 500 gets about 6.5. Never zero, so common skills still count a
    little.

    Also returns the average weight of one skill request across all postings, used to pad
    postings with few skills."""
    n = len(skills_by_posting)
    counts: dict[str, int] = {}
    for skills in skills_by_posting.values():
        for skill in skills:
            counts[skill] = counts.get(skill, 0) + 1
    idf = {s: math.log((1 + n) / (1 + df)) + 1.0 for s, df in counts.items()}
    n_requests = sum(counts.values())
    mean = sum(idf[s] * df for s, df in counts.items()) / n_requests
    return idf, mean


def _names(items: list[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _reason(matched: list[str], missing: list[str], n_skills: int) -> str:
    if not missing:
        if n_skills <= N_REASON_SKILLS:
            return f"It asks for {_names(matched)}, and you have all of them." if n_skills > 1 else f"It asks only for {matched[0]}, which you have."
        return f"You have all {n_skills} skills it asks for, including {_names(matched[:N_REASON_SKILLS])}."
    text = f"You have {len(matched)} of the {n_skills} skills it asks for, including {_names(matched[:N_REASON_SKILLS])}"
    if missing:
        text += f", but not {_names(missing[:2])}"
    return text + "."


def match_jobs(
    profile,
    jobs: pd.DataFrame,
    job_skills: pd.DataFrame,
    role: str | None = None,
    top_n: int = 10,
    live_days: int = 14,
) -> list[JobMatch]:
    """Score every live posting against the resume and return the best `top_n`.

    A posting needs at least one skill in common with the resume to be returned. Returns
    an empty list when nothing qualifies.
    """
    person = {
        str(name).casefold(): str(evidence)
        for name, evidence in (getattr(profile, "skills", None) or {}).items()
    }
    if not person or top_n <= 0:
        return []

    live = _live_jobs(jobs, role, live_days)
    skills_by_posting = _posting_skills(job_skills, live)
    if not skills_by_posting:
        return []
    idf, mean_weight = _idf(skills_by_posting)

    scored: list[tuple[float, str, str, list[str], list[str], int]] = []
    for (source, source_id), skills in skills_by_posting.items():
        total = 0.0
        have = 0.0
        matched: list[str] = []
        missing: list[str] = []
        for skill in skills:
            weight = idf[skill]
            total += weight
            evidence = person.get(skill.casefold())
            if evidence is None:
                missing.append(skill)
            else:
                have += weight * EVIDENCE_WEIGHT.get(evidence, LISTED_WEIGHT)
                matched.append(skill)
        if not matched:
            continue
        total += mean_weight * max(0, FEW_SKILLS - len(skills))
        score = round(have / total, 4)
        # rarest first, ties by name
        matched.sort(key=lambda s: (-idf[s], s))
        missing.sort(key=lambda s: (-idf[s], s))
        scored.append((score, source_id, source, matched, missing, len(skills)))

    scored.sort(key=lambda r: (-r[0], r[1], r[2]))
    top = scored[:top_n]
    if not top:
        return []

    rows = live.assign(source=live["source"].astype(str), source_id=live["source_id"].astype(str))
    rows = rows.drop_duplicates(["source", "source_id"]).set_index(["source", "source_id"])

    out: list[JobMatch] = []
    for score, source_id, source, matched, missing, n_skills in top:
        row = rows.loc[(source, source_id)]
        remote = _clean(row.get("remote"))
        out.append(
            JobMatch(
                source=source,
                source_id=source_id,
                title=_clean(row.get("title")) or "",
                company=_clean(row.get("company")),
                location=_clean(row.get("location")),
                url=_clean(row.get("url")),
                role=_clean(row.get("role")),
                seniority=_clean(row.get("seniority")),
                german=_clean(row.get("german")),
                remote=None if remote is None else bool(remote),
                score=score,
                matched_skills=matched,
                missing_skills=missing,
                reason=_reason(matched, missing, n_skills),
            )
        )
    return out
