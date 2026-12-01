"""Streamlit dashboard over the DuckDB warehouse.

Run:  streamlit run app/dashboard.py
"""

import json
import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from jobmarket.config import DASHBOARD_DB_PATH as DB_PATH  # noqa: E402
from jobmarket.config import PROFILE_PATH  # noqa: E402
from jobmarket.geo import GERMANY, OTHER, UNSPECIFIED  # noqa: E402
from jobmarket.roles import ROLE_LABELS  # noqa: E402
from jobmarket.skills import SKILLS_BY_NAME  # noqa: E402
from jobmarket.warehouse import connect  # noqa: E402

st.set_page_config(page_title="German job market: DE and AI/ML", layout="wide")


@st.cache_data(ttl=600)
def load() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    con = connect(DB_PATH, read_only=True)
    jobs = con.execute("SELECT * EXCLUDE (description) FROM jobs WHERE NOT is_duplicate").df()
    skills = con.execute(
        "SELECT s.* FROM job_skills s JOIN jobs j USING (source, source_id) WHERE NOT j.is_duplicate"
    ).df()
    daily = con.execute("SELECT * FROM daily_snapshot").df()
    con.close()
    return jobs, skills, daily


def load_profile() -> dict[str, str]:
    try:
        skills = json.loads(PROFILE_PATH.read_text(encoding="utf-8")).get("skills", {})
    except (OSError, ValueError):
        return {}
    unknown = [s for s in skills if s not in SKILLS_BY_NAME]
    if unknown:
        st.warning(f"profile.json has skills that are not in the catalog and will be ignored: {', '.join(unknown)}")
    return {s: e for s, e in skills.items() if s in SKILLS_BY_NAME}


if not Path(DB_PATH).exists():
    st.error("No warehouse yet. Run `python -m jobmarket run` first.")
    st.stop()

try:
    jobs, skills, daily = load()
except Exception as e:  # tables missing before the first build
    st.error(f"Could not read the warehouse ({e}). Run `python -m jobmarket run` first.")
    st.stop()

if jobs.empty:
    st.warning("The warehouse has no Data Engineering or AI/ML postings yet.")
    st.stop()

st.title("German job market for Data Engineering and AI/ML roles")
first, last = jobs["first_seen"].min(), jobs["last_seen"].max()
st.caption(
    f"{len(jobs):,} unique Data Engineering and AI/ML postings (all countries) seen between {first:%d %b %Y} and {last:%d %b %Y}. "
    "Source: Arbeitnow job board API (arbeitnow.com)."
)

with st.sidebar:
    role_key = st.radio("Role", list(ROLE_LABELS), format_func=ROLE_LABELS.get)
    countries = [GERMANY, UNSPECIFIED, OTHER]
    chosen_countries = st.multiselect(
        "Country (guessed from location)", countries, default=[GERMANY, UNSPECIFIED],
        help="Arbeitnow also lists jobs in the UK, France, Switzerland and the Netherlands.",
    )
    seniorities = sorted(jobs["seniority"].unique())
    chosen_seniority = st.multiselect("Seniority", seniorities, default=seniorities)
    german_filter = st.radio("German", ["all postings", "German not required"], index=0)

view = jobs[(jobs["role"] == role_key) & (jobs["seniority"].isin(chosen_seniority)) & (jobs["country"].isin(chosen_countries))]
if german_filter == "German not required":
    view = view[view["german"] != "required"]
view_skills = skills.merge(view[["source", "source_id"]], on=["source", "source_id"])
n = len(view)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Postings", f"{n:,}")
c2.metric("German required", f"{(view['german'] == 'required').mean():.0%}" if n else "n/a")
c3.metric("Remote", f"{view['remote'].fillna(False).mean():.0%}" if n else "n/a")
c4.metric("Median days online", f"{view['days_seen'].median():.0f}" if n else "n/a")

if n == 0:
    st.info("No postings match these filters.")
    st.stop()

demand = (
    view_skills.groupby(["skill", "category"]).size().rename("postings").reset_index()
    .assign(share=lambda d: d["postings"] / n)
    .sort_values("postings", ascending=False)
)

tab_skills, tab_profile, tab_trend, tab_table = st.tabs(["Skills in demand", "My profile vs market", "Over time", "Postings"])

with tab_skills:
    top = demand.head(30)
    chart = (
        alt.Chart(top)
        .mark_bar()
        .encode(
            x=alt.X("share:Q", axis=alt.Axis(format="%"), title="Share of postings"),
            y=alt.Y("skill:N", sort="-x", title=None),
            color=alt.Color("category:N", title="Category"),
            tooltip=["skill", "category", "postings", alt.Tooltip("share:Q", format=".0%")],
        )
        .properties(height=max(300, 22 * len(top)))
    )
    st.altair_chart(chart, use_container_width=True)
    by_cat = demand.groupby("category")["postings"].sum().sort_values(ascending=False)
    st.caption("Mentions per category: " + ", ".join(f"{c} {v}" for c, v in by_cat.items()))

with tab_profile:
    profile = load_profile()
    st.write(
        "Coverage is the share of skill demand you already have, weighted by how often each skill "
        "appears in the top 30 for this role. Edit `profile.json` to change your skills."
    )
    top30 = demand.head(30).copy()
    top30["you_have"] = top30["skill"].isin(profile)
    coverage = top30.loc[top30["you_have"], "share"].sum() / top30["share"].sum()
    project_only = top30[top30["skill"].map(lambda s: profile.get(s) == "project")]
    coverage_project = project_only["share"].sum() / top30["share"].sum()

    m1, m2 = st.columns(2)
    m1.metric("Coverage of top 30 skills", f"{coverage:.0%}")
    m2.metric("Coverage with project evidence only", f"{coverage_project:.0%}")

    gaps = top30[~top30["you_have"]][["skill", "category", "postings", "share"]]
    have = top30[top30["you_have"]][["skill", "category", "postings", "share"]].assign(
        evidence=lambda d: d["skill"].map(profile)
    )
    left, right = st.columns(2)
    with left:
        st.subheader("Biggest gaps")
        st.dataframe(gaps.head(12).style.format({"share": "{:.0%}"}), hide_index=True, use_container_width=True)
    with right:
        st.subheader("Skills you already have")
        st.dataframe(have.style.format({"share": "{:.0%}"}), hide_index=True, use_container_width=True)

with tab_trend:
    if daily["day"].nunique() < 7:
        st.info(
            f"Only {daily['day'].nunique()} day(s) of data so far. Trends become meaningful after a few weeks "
            "of daily runs."
        )
    live = (
        daily[(daily["role"] == role_key) & (daily["country"].isin(chosen_countries))]
        .groupby("day", as_index=False)["live_postings"].sum()
    )
    if not live.empty:
        st.subheader("Live postings per day")
        st.altair_chart(
            alt.Chart(live).mark_line(point=True).encode(x=alt.X("day:T", title=None), y=alt.Y("live_postings:Q", title="Postings")),
            use_container_width=True,
        )
    st.subheader("Skill share by week a posting was first seen")
    picks = st.multiselect("Skills", demand["skill"].tolist(), default=demand["skill"].head(5).tolist())
    if picks:
        v = view.assign(week=view["first_seen"].dt.to_period("W").dt.start_time)
        per_week = v.groupby("week").size().rename("total")
        hits = (
            view_skills[view_skills["skill"].isin(picks)]
            .merge(v[["source", "source_id", "week"]], on=["source", "source_id"])
            .groupby(["week", "skill"]).size().rename("n").reset_index()
            .merge(per_week, on="week")
            .assign(share=lambda d: d["n"] / d["total"])
        )
        st.altair_chart(
            alt.Chart(hits).mark_line(point=True).encode(
                x=alt.X("week:T", title=None),
                y=alt.Y("share:Q", axis=alt.Axis(format="%"), title="Share of new postings"),
                color="skill:N",
                tooltip=["week:T", "skill", "n", alt.Tooltip("share:Q", format=".0%")],
            ),
            use_container_width=True,
        )

with tab_table:
    search = st.text_input("Filter by title or company")
    table = view
    if search:
        mask = view["title"].str.contains(search, case=False, na=False) | view["company"].str.contains(search, case=False, na=False)
        table = view[mask]
    st.dataframe(
        table[["title", "company", "location", "seniority", "german", "remote", "first_seen", "days_seen", "url"]]
        .sort_values("first_seen", ascending=False),
        hide_index=True,
        use_container_width=True,
        column_config={"url": st.column_config.LinkColumn("link", display_text="open")},
    )
