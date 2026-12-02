"""Page 1: upload a resume PDF, see which field fits and what that field asks for.

Privacy: the PDF is read from memory and never written anywhere. Only the parsed skills,
past job titles and parser warnings are kept in this browser session, so changing the
field does not parse the file again. The resume text is dropped right after parsing.
"""

from __future__ import annotations

from types import SimpleNamespace

import altair as alt
import pandas as pd
import streamlit as st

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
    st.write(
        "Upload your resume as a PDF. We find the skills in it, tell you which of 17 tech fields "
        "in the German job market fits you best, and show what that field asks for."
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
        st.info("No resume uploaded yet. The Market overview page works without one.")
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


def render_results(profile, market: Market) -> None:
    """Everything below the uploader. `profile` needs .skills, .job_titles and .warnings."""
    for w in getattr(profile, "warnings", []) or []:
        st.warning(w)

    ranking = rank_fields(profile, market.demand)
    if not ranking.enough_information:
        st.warning(ranking.message)
        if profile.skills:
            st.caption("Skills we found: " + ", ".join(profile.skills))
        return

    best = ranking.best
    st.subheader("Your best field")
    st.markdown(f"## {best.label}")
    st.write(f"Score {best.score:.0%}. {ranking.message}")
    for reason in best.reasons:
        st.markdown(f"- {reason}")

    top5 = pd.DataFrame([{"field": f.label, "score": f.score} for f in ranking.fields[:5]])
    st.altair_chart(
        alt.Chart(top5)
        .mark_bar()
        .encode(
            x=alt.X("score:Q", axis=alt.Axis(format="%"), title="Score", scale=alt.Scale(domain=[0, 1])),
            y=alt.Y("field:N", sort="-x", title=None, axis=alt.Axis(labelLimit=320)),
            tooltip=["field", alt.Tooltip("score:Q", format=".0%")],
        )
        .properties(height=180, title="Top 5 fields"),
        width="stretch",
    )

    st.divider()
    by_role = {f.role: f for f in ranking.fields}
    role = st.selectbox(
        "Look at a field",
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
        c1.metric("Postings (30 days)", f"{int(summary['postings']):,}")
        c2.metric("German required", f"{summary['pct_german_required']:.0f}%")
        c3.metric("Remote", f"{summary['pct_remote']:.0f}%")
        c4.metric("Median days online", f"{summary['median_days_online']:.0f}")
        st.caption("Seniority: " + seniority_mix(summary))
        if summary["postings"] < 20:
            st.caption("Fewer than 20 postings in this field. Treat the numbers as a rough first look.")

    left, right = st.columns(2)
    with left:
        st.subheader("Skills you have")
        if chosen.matched:
            st.dataframe(
                pd.DataFrame(chosen.matched, columns=["skill", "evidence", "share"]),
                hide_index=True,
                width="stretch",
                column_config={"share": st.column_config.ProgressColumn("share of postings", format="percent", min_value=0, max_value=1)},
            )
            st.caption('"used" means it appears in a job or project, "listed" means only in a skills list.')
        else:
            st.write("None of this field's top skills are in your resume.")
        others = [s for s in profile.skills if s not in {m[0] for m in chosen.matched}]
        if others:
            st.caption("Other skills we found: " + ", ".join(others))
    with right:
        st.subheader("Top missing skills")
        if missing:
            st.dataframe(
                pd.DataFrame(missing, columns=["skill", "share"]),
                hide_index=True,
                width="stretch",
                column_config={"share": st.column_config.ProgressColumn("share of postings", format="percent", min_value=0, max_value=1)},
            )
        else:
            st.write("You already show every skill this field asks for.")

    st.subheader("Job matches")
    matches = None
    if match_jobs is None:
        st.info("Job matching is not available yet.")
    else:
        matches = match_jobs(profile, market.jobs, market.job_skills, role=role, top_n=10)
        if not matches:
            st.write("No live postings in this field match your skills right now.")
        for m in matches:
            where = ", ".join(md(x) for x in (m.company, m.location) if x)
            title = f"[{md(m.title)}]({m.url})" if m.url else md(m.title)
            st.markdown(f"**{title}**{' at ' + where if where else ''}  \nMatch {m.score:.0%}. {m.reason}")
            st.caption(
                "You have: " + (", ".join(m.matched_skills) or "none")
                + ". Missing: " + (", ".join(m.missing_skills) or "none") + "."
            )

    report = build_report(profile.skills, ranking, chosen, summary, missing, matches)
    st.download_button("Download report", report, file_name="resume-check.md", mime="text/markdown")
