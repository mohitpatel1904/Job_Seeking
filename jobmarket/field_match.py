"""Rank the 17 tech fields for one resume.

Input is a parsed resume (any object with `.skills: dict[str, str]`, skill name -> "used"
or "listed", and `.job_titles: list[str]`) and the `field_skill_demand` table: for each
field (`role`), the share of its postings that ask for each skill.

For each field we look at its `top_n` most asked skills and measure how much of that demand
the person covers. A skill the person has used in a job or project counts fully, a skill
that only appears in a skills list counts half. A past job title that maps to the field adds
a small bonus. The best field comes first.

Everything is deterministic: same input, same output, ties broken by field name.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import pandas as pd

from jobmarket.roles import FIELD_LABELS, SOFTWARE_GENERAL, classify_role
from jobmarket.skills import SKILLS_BY_NAME

EVIDENCE_WEIGHT = {"used": 1.0, "listed": 0.5}
LISTED_WEIGHT = EVIDENCE_WEIGHT["listed"]  # used for any evidence label we do not know

TITLE_BONUS = 0.15

# "Software Engineer (general)" overlaps with every coding field, so it would often score
# close to the top for any developer. It is shifted down by this margin: it only wins when
# no specific field is within 0.05 of it.
GENERAL_MARGIN = 0.05

MIN_SKILLS = 4

# Below this score we do not name a field. With the IDF weighting below, a resume that
# shares only a few generic skills (Git, Agile, English) with a field lands well under 0.10,
# while a resume with 5 or more of a field's specific skills lands above it. On the live
# data a focused backend or data resume scores 0.25 or more, so 0.10 only rejects
# resumes where no field has real support.
MIN_SCORE = 0.10

N_MISSING = 8


@dataclass
class FieldScore:
    role: str
    label: str
    score: float
    coverage: float
    title_bonus: float
    matched: list[tuple[str, str, float]] = field(default_factory=list)
    missing: list[tuple[str, float]] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)


@dataclass
class FieldRanking:
    fields: list[FieldScore]
    enough_information: bool
    message: str

    @property
    def best(self) -> FieldScore | None:
        return self.fields[0] if self.fields else None


def _label(role: str) -> str:
    return FIELD_LABELS.get(role, role.replace("_", " ").title())


def _top_skills(demand: pd.DataFrame, top_n: int) -> dict[str, list[tuple[str, float]]]:
    """Each field's top_n skills by share, highest first, ties by skill name."""
    df = demand[["role", "skill", "share"]].dropna()
    df = df.groupby(["role", "skill"], as_index=False)["share"].max()
    df = df[df["share"] > 0].sort_values(["role", "share", "skill"], ascending=[True, False, True])
    out: dict[str, list[tuple[str, float]]] = {}
    for role, group in df.groupby("role", sort=True):
        out[str(role)] = [(str(s), float(v)) for s, v in zip(group["skill"], group["share"])][:top_n]
    return out


def _idf(top: dict[str, list[tuple[str, float]]]) -> dict[str, float]:
    """Weight in (0, 1] for each skill: 1 for a skill in one field's top list, near 0 for a
    skill in every field's top list.

    Git, Agile, English, SQL and similar basics sit in the top list of almost every field.
    If they counted at full weight, any resume with them would look like a fit everywhere,
    and the field with the most generic demand would win. This is the IDF idea from text
    search: idf = log((R + 1) / df) / log(R + 1), where R is the number of fields and df the
    number of fields that have the skill in their top list. It is never zero, so generic
    skills still help a little, but they cannot decide the field.
    """
    n_roles = len(top)
    counts: dict[str, int] = {}
    for skills in top.values():
        for skill, _ in skills:
            counts[skill] = counts.get(skill, 0) + 1
    denom = math.log(n_roles + 1)
    return {s: math.log((n_roles + 1) / df) / denom for s, df in counts.items()}


def _person_skills(profile) -> dict[str, str]:
    """Skill name -> evidence, with names matched case-insensitively later."""
    skills = getattr(profile, "skills", None) or {}
    return {str(k): str(v) for k, v in skills.items()}


def _title_roles(profile) -> dict[str, str]:
    """Field -> first past job title that classifies into it."""
    out: dict[str, str] = {}
    for title in getattr(profile, "job_titles", None) or []:
        role = classify_role(title)
        if role and role not in out:
            out[role] = title
    return out


def _names(items: list[str], limit: int = 3) -> str:
    items = items[:limit]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _score_role(
    role: str,
    top: list[tuple[str, float]],
    idf: dict[str, float],
    person: dict[str, str],
    title: str | None,
) -> FieldScore:
    label = _label(role)
    total = 0.0
    have = 0.0
    matched: list[tuple[str, str, float]] = []
    missing: list[tuple[str, float]] = []
    for skill, share in top:
        weight = share * idf.get(skill, 1.0)
        total += weight
        evidence = person.get(skill.casefold())
        if evidence is None:
            missing.append((skill, share))
        else:
            have += weight * EVIDENCE_WEIGHT.get(evidence, LISTED_WEIGHT)
            matched.append((skill, evidence, share))
    coverage = have / total if total > 0 else 0.0
    bonus = TITLE_BONUS if title else 0.0
    score = min(1.0, coverage + bonus)
    if role == SOFTWARE_GENERAL:
        score = max(0.0, score - GENERAL_MARGIN)

    reasons = [
        f"You have {len(matched)} of the {len(top)} skills {label} postings ask for most, "
        f"covering {coverage:.0%} of that demand."
    ]
    if matched:
        reasons.append(f"Your strongest matches are {_names([m[0] for m in matched])}.")
    if title:
        reasons.append(f'Your past job title "{title}" belongs to this field.')
    elif missing:
        reasons.append(f"Often asked but not in your resume: {_names([m[0] for m in missing])}.")

    return FieldScore(
        role=role,
        label=label,
        score=round(score, 4),
        coverage=round(coverage, 4),
        title_bonus=bonus,
        matched=matched,
        missing=missing[:N_MISSING],
        reasons=reasons,
    )


def rank_fields(profile, demand: pd.DataFrame, top_n: int = 30) -> FieldRanking:
    """Score every field in `demand` against the resume and sort best first."""
    raw = _person_skills(profile)
    person = {name.casefold(): ev for name, ev in raw.items()}
    catalog = {name.casefold() for name in SKILLS_BY_NAME}
    n_catalog = sum(1 for name in person if name in catalog)

    top = _top_skills(demand, top_n) if demand is not None and len(demand) else {}
    if not top:
        return FieldRanking([], False, "There is no market data yet, so we cannot rank the fields.")

    idf = _idf(top)
    titles = _title_roles(profile)
    scores = [_score_role(role, skills, idf, person, titles.get(role)) for role, skills in top.items()]
    scores.sort(key=lambda s: (-s.score, s.role))

    best = scores[0]
    if n_catalog < MIN_SKILLS:
        found = "no skills" if n_catalog == 0 else f"only {n_catalog} skill" + ("" if n_catalog == 1 else "s")
        return FieldRanking(scores, False, f"We found {found} in your resume, not enough to tell your field.")
    if best.score < MIN_SCORE:
        return FieldRanking(
            scores,
            False,
            f"Your skills do not match any field clearly (best is {best.label} at {best.score:.0%}), "
            "so we cannot tell your field yet.",
        )

    message = f"Your resume fits {best.label} best."
    if len(scores) > 1 and best.score - scores[1].score < 0.03:
        message = f"Your resume fits {best.label} best, with {scores[1].label} very close behind."
    return FieldRanking(scores, True, message)
