"""Page 1: upload a resume PDF, see which field fits and what that field asks for.

Privacy: the PDF is read from memory and never written anywhere. Only the parsed skills,
past job titles and parser warnings are kept in this browser session, so changing the
field does not parse the file again. The resume text is dropped right after parsing.
"""

from __future__ import annotations

import html
from types import SimpleNamespace

import altair as alt
import pandas as pd
import streamlit as st

from app import theme
from app.data import Market, load_market
from app.report import _md as md
from app.report import build_report, seniority_mix
from jobmarket.field_match import rank_fields
from jobmarket.resume import ResumeReadError, parse_resume

try:
    from jobmarket.job_match import match_jobs
except ImportError:  # phase 6 not merged yet
    match_jobs = None

MAX_MB = 5
N_MISSING = 10
SESSION_KEY = "resume_profile"


def _parse(data: bytes) -> SimpleNamespace:
    """Parse and keep only what the page needs. Raises ResumeReadError."""
    profile = parse_resume(data)
    return SimpleNamespace(
        skills=dict(profile.skills),
        job_titles=list(profile.job_titles),
        warnings=list(profile.warnings),
        language=profile.language,
    )


def missing_skills(demand: pd.DataFrame, role: str, skills: dict[str, str], n: int = N_MISSING) -> list[tuple[str, float]]:
    """The field's most asked skills that the resume does not show, highest share first."""
    have = {s.casefold() for s in skills}
    d = demand[demand["role"] == role].sort_values(["share", "skill"], ascending=[False, True])
    d = d[~d["skill"].str.casefold().isin(have)]
    return [(r.skill, float(r.share)) for r in d.head(n).itertuples()]


def _summary_row(summary: pd.DataFrame, role: str) -> dict | None:
    rows = summary[summary["role"] == role]
    return None if rows.empty else rows.iloc[0].to_dict()


def render() -> None:
    st.title("Check my resume")
    st.markdown(
        '<p class="lede">Upload your resume as a PDF. We find the skills in it, say which of 17 tech fields '
        "in the German job market fits you best, and show what that field asks for.</p>",
        unsafe_allow_html=True,
    )
    upload = st.file_uploader(
        f"Resume (PDF, up to {MAX_MB} MB)", type=["pdf"], max_upload_size=MAX_MB, key="resume_upload"
    )
    st.caption(
        "Your file is read in memory only. It is not saved, logged or sent anywhere. "
        "The page keeps just the list of skills it found, and only until you close the tab."
    )

    market = load_market()
    if market is None:
        return

    if upload is None:
        st.session_state.pop(SESSION_KEY, None)
        theme.note("No resume uploaded yet. The Market overview page works without one.")
        return

    data = upload.getvalue()
    if len(data) > MAX_MB * 1024 * 1024:
        st.error(f"The file is larger than {MAX_MB} MB. Please upload a smaller PDF.")
        return

    cached = st.session_state.get(SESSION_KEY)
    if cached is None or cached[0] != upload.file_id:
        try:
            profile = _parse(data)
        except ResumeReadError as e:
            st.session_state.pop(SESSION_KEY, None)
            st.error(f"We could not read this file. {e}")
            return
        st.session_state[SESSION_KEY] = (upload.file_id, profile)
    else:
        profile = cached[1]
    del data

    render_results(profile, market)


def _top_fields_chart(ranking) -> alt.Chart:
    """Best field in teal, the next four in grey for context."""
    top5 = pd.DataFrame(
        [{"field": f.label, "score": f.score, "best": i == 0} for i, f in enumerate(ranking.fields[:5])]
    )
    base = alt.Chart(top5).encode(
        y=alt.Y("field:N", sort=top5["field"].tolist(), title=None, axis=alt.Axis(labelLimit=260, labelColor=theme.INK)),
        x=alt.X("score:Q", title=None, scale=alt.Scale(domain=[0, 1.18]), axis=alt.Axis(format="%", values=[0, 0.25, 0.5, 0.75, 1])),
    )
    bars = base.mark_bar(height=18, cornerRadiusEnd=2).encode(
        color=alt.condition("datum.best", alt.value(theme.TEAL), alt.value(theme.GREY)),
        tooltip=["field", alt.Tooltip("score:Q", format=".0%")],
    )
    text = base.mark_text(align="left", dx=6, color=theme.INK, fontSize=12).encode(
        text=alt.Text("score:Q", format=".0%")
    )
    return theme.style((bars + text).properties(height=5 * 30))


def _skills_chart(chosen, missing: list[tuple[str, float]]) -> alt.Chart:
    """Skills of the field you show (teal) and its most asked ones you do not show (terracotta)."""
    rows = [
        {"skill": s, "share": share, "status": "you have it", "note": f"{share:.0%}, {ev}"}
        for s, ev, share in chosen.matched
    ] + [{"skill": s, "share": share, "status": "missing", "note": f"{share:.0%}"} for s, share in missing]
    df = pd.DataFrame(rows).sort_values("share", ascending=False)
    base = alt.Chart(df).encode(
        y=alt.Y("skill:N", sort=df["skill"].tolist(), title=None, axis=alt.Axis(labelLimit=220, labelColor=theme.INK)),
        x=alt.X(
            "share:Q",
            title="Share of this field's postings that ask for it",
            scale=alt.Scale(domain=[0, 1.18]),
            axis=alt.Axis(format="%", values=[0, 0.25, 0.5, 0.75, 1]),
        ),
    )
    bars = base.mark_bar(height=14, cornerRadiusEnd=2).encode(
        color=alt.Color(
            "status:N",
            title=None,
            scale=alt.Scale(domain=["you have it", "missing"], range=[theme.TEAL, theme.TERRACOTTA]),
        ),
        tooltip=["skill", "status", alt.Tooltip("share:Q", format=".0%", title="share of postings")],
    )
    text = base.mark_text(align="left", dx=6, color=theme.MUTED, fontSize=11).encode(text="note:N")
    return theme.style((bars + text).properties(height=max(160, 24 * len(df))))


def _job_list(matches) -> str:
    """Matches as one HTML list. Every value from a posting is escaped."""
    items = []
    for m in matches:
        title = html.escape(md(m.title))
        if m.url and str(m.url).startswith(("http://", "https://")):
            title = f'<a href="{html.escape(m.url, quote=True)}" target="_blank" rel="noopener">{title}</a>'
        where = html.escape(", ".join(md(x) for x in (m.company, m.location) if x))
        have = html.escape(", ".join(m.matched_skills) or "none")
        gap = html.escape(", ".join(m.missing_skills) or "none")
        items.append(
            f'<li><div class="job-head"><span class="job-title">{title}</span>'
            f'<span class="job-score">{m.score:.0%} match</span></div>'
            f'<div class="job-where">{where}</div>'
            f'<div class="job-reason">{html.escape(getattr(m, "reason", "") or "")}</div>'
            f'<div class="job-skills"><span class="has">You have:</span> {have}<br>'
            f'<span class="gap">Missing:</span> {gap}</div></li>'
        )
    return '<ul class="jobs">' + "".join(items) + "</ul>"


def render_results(profile, market: Market) -> None:
    """Everything below the uploader. `profile` needs .skills, .job_titles and .warnings."""
    warnings = getattr(profile, "warnings", []) or []
    if warnings:
        theme.note(" ".join(warnings), tone="gap")

    ranking = rank_fields(profile, market.demand)
    if not ranking.enough_information:
        theme.note(ranking.message, tone="gap")
        if profile.skills:
            st.caption("Skills we found: " + ", ".join(profile.skills))
        return

    best = ranking.best
    theme.label("Your best field")
    left, right = st.columns([5, 6], gap="large")
    with left:
        st.markdown(f"## {best.label}")
        st.markdown('<div class="best-rule"></div>', unsafe_allow_html=True)
        st.write(f"Score {best.score:.0%}. {ranking.message}")
        st.markdown("\n".join(f"- {r}" for r in best.reasons))
    with right:
        st.caption("Top 5 fields by score")
        st.altair_chart(_top_fields_chart(ranking), width="stretch", theme=None)

    theme.label("Look closer at one field")
    by_role = {f.role: f for f in ranking.fields}
    role = st.selectbox(
        "Field",
        list(by_role),
        index=0,
        format_func=lambda r: f"{by_role[r].label} ({by_role[r].score:.0%})",
        key="resume_field",
    )
    st.session_state["chosen_field"] = role
    chosen = by_role[role]
    summary = _summary_row(market.summary, role)
    missing = missing_skills(market.demand, role, profile.skills)

    if summary:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Postings, 30 days", f"{int(summary['postings']):,}")
        c2.metric("German required", f"{summary['pct_german_required']:.0f}%")
        c3.metric("Remote", f"{summary['pct_remote']:.0f}%")
        c4.metric("Median days online", f"{summary['median_days_online']:.0f}")
        caption = "Seniority: " + seniority_mix(summary) + "."
        if summary["postings"] < 20:
            caption += " Fewer than 20 postings in this field, so treat the numbers as a rough first look."
        st.caption(caption)

    theme.label("What this field asks for")
    if chosen.matched or missing:
        st.altair_chart(_skills_chart(chosen, missing), width="stretch", theme=None)
        st.caption('"used" means the skill shows up in a job or project, "listed" means only in a skills list.')
    if not chosen.matched:
        st.write("None of this field's top skills are in your resume.")
    if not missing:
        st.write("You already show every skill this field asks for.")
    others = [s for s in profile.skills if s not in {m[0] for m in chosen.matched}]
    if others:
        st.caption("Other skills we found: " + ", ".join(others))

    theme.label("Job matches")
    matches = None
    if match_jobs is None:
        theme.note("Job matching is not available yet.")
    else:
        matches = match_jobs(profile, market.jobs, market.job_skills, role=role, top_n=10)
        if not matches:
            st.write("No live postings in this field match your skills right now.")
        else:
            st.markdown(_job_list(matches), unsafe_allow_html=True)

    st.write("")
    report = build_report(profile.skills, ranking, chosen, summary, missing, matches)
    st.download_button("Download report", report, file_name="resume-check.md", mime="text/markdown")
