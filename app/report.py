"""Build the downloadable Markdown report for one resume check.

The report holds only the skills found in the resume and market numbers. It never takes the
resume text, so names, emails and phone numbers cannot end up in it.
"""

from __future__ import annotations

from datetime import date

SENIORITY_COLUMNS = [
    ("pct_intern", "intern"),
    ("pct_junior", "junior"),
    ("pct_senior", "senior"),
    ("pct_lead", "lead"),
    ("pct_not_stated", "not stated"),
]


def _md(text) -> str:
    """Keep table cells and link text from breaking the Markdown."""
    return str(text or "").replace("|", "/").replace("[", "(").replace("]", ")").replace("\n", " ").strip()


def seniority_mix(summary: dict | None) -> str:
    if not summary:
        return "n/a"
    parts = [f"{name} {summary[col]:.0f}%" for col, name in SENIORITY_COLUMNS if summary.get(col) is not None]
    return ", ".join(parts) if parts else "n/a"


def build_report(
    skills: dict[str, str],
    ranking,
    chosen,
    summary: dict | None,
    missing: list[tuple[str, float]],
    matches: list | None,
    today: date | None = None,
) -> str:
    """Markdown report. `ranking` is a FieldRanking, `chosen` the FieldScore shown on the page."""
    today = today or date.today()
    best = ranking.best
    lines = [
        "# Resume check",
        "",
        f"Made on {today:%d %b %Y} from German tech job postings (source: Arbeitnow).",
        "",
        "## Best field",
        "",
        f"**{best.label}** (score {best.score:.0%}). {ranking.message}",
        "",
    ]
    lines += [f"- {r}" for r in best.reasons]
    lines += ["", "Top 5 fields:", "", "| Field | Score |", "|---|---|"]
    lines += [f"| {f.label} | {f.score:.0%} |" for f in ranking.fields[:5]]

    lines += ["", "## Skills found in your resume", ""]
    if skills:
        lines += [f"- {name} ({'used in a job or project' if ev == 'used' else 'listed'})" for name, ev in skills.items()]
    else:
        lines.append("None found.")

    lines += ["", f"## {chosen.label}", ""]
    if chosen.role != best.role:
        lines += [f"You picked this field yourself. Your score here is {chosen.score:.0%}.", ""]
    if summary:
        lines += [
            f"- Postings in the last 30 days: {int(summary['postings'])}",
            f"- German required: {summary['pct_german_required']:.0f}%",
            f"- Remote: {summary['pct_remote']:.0f}%",
            f"- Seniority: {seniority_mix(summary)}",
            "",
        ]
    lines += ["Skills you have that this field asks for:", ""]
    if chosen.matched:
        lines += [f"- {s} ({ev}, in {share:.0%} of postings)" for s, ev, share in chosen.matched]
    else:
        lines.append("- none of the top skills")
    lines += ["", "Most asked skills you do not show yet:", ""]
    lines += [f"- {s} (in {share:.0%} of postings)" for s, share in missing] or ["- none"]

    lines += ["", "## Job matches", ""]
    if matches is None:
        lines.append("Job matching is not available yet.")
    elif not matches:
        lines.append("No live postings in this field match your skills right now.")
    for m in matches or []:
        where = ", ".join(x for x in (_md(m.company), _md(m.location)) if x)
        title = f"[{_md(m.title)}]({m.url})" if m.url else _md(m.title)
        lines.append(f"- {title}{' at ' + where if where else ''} (match {m.score:.0%})")
        if m.matched_skills:
            lines.append(f"  - you have: {', '.join(m.matched_skills)}")
        if m.missing_skills:
            lines.append(f"  - missing: {', '.join(m.missing_skills)}")
    lines.append("")
    return "\n".join(lines)
