"""Page 2: market overview for any of the 17 fields."""

from __future__ import annotations

import altair as alt
import streamlit as st

from app.data import load_market
from jobmarket.roles import FIELD_LABELS


def render() -> None:
    market = load_market()
    if market is None:
        return
    jobs, skills, daily = market.jobs, market.job_skills, market.daily

    st.title("German tech job market")
    if jobs.empty:
        st.warning("The market data has no postings yet.")
        return
    first, last = jobs["first_seen"].min(), jobs["last_seen"].max()
    st.caption(
        f"{len(jobs):,} unique tech postings in Germany, in {jobs['role'].nunique()} fields, seen between "
        f"{first:%d %b %Y} and {last:%d %b %Y}. Source: Arbeitnow job board API (arbeitnow.com)."
    )

    counts = jobs["role"].value_counts()
    fields = list(FIELD_LABELS)
    default = st.session_state.get("chosen_field")
    if default not in fields:
        default = counts.index[0] if not counts.empty else fields[0]
    with st.sidebar:
        role_key = st.selectbox(
            "Field",
            fields,
            index=fields.index(default),
            format_func=lambda f: f"{FIELD_LABELS[f]} ({int(counts.get(f, 0))})",
            key="market_field",
        )
        seniorities = sorted(jobs["seniority"].dropna().unique())
        chosen_seniority = st.multiselect("Seniority", seniorities, default=seniorities)
        german_filter = st.radio("German", ["all postings", "German not required"], index=0)
    if counts.get(role_key, 0) < 20:
        st.warning("Fewer than 20 postings in this field so far. Treat the numbers as a rough first look.")

    view = jobs[(jobs["role"] == role_key) & (jobs["seniority"].isin(chosen_seniority))]
    if german_filter == "German not required":
        view = view[view["german"] != "required"]
    view_skills = skills.merge(view[["source", "source_id"]], on=["source", "source_id"])
    n = len(view)

    st.subheader(FIELD_LABELS[role_key])
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Postings", f"{n:,}")
    c2.metric("German required", f"{(view['german'] == 'required').mean():.0%}" if n else "n/a")
    c3.metric("Remote", f"{view['remote'].fillna(False).astype(bool).mean():.0%}" if n else "n/a")
    c4.metric("Median days online", f"{view['days_seen'].median():.0f}" if n else "n/a")

    if n == 0:
        st.info("No postings match these filters.")
        return

    demand = (
        view_skills.groupby(["skill", "category"]).size().rename("postings").reset_index()
        .assign(share=lambda d: d["postings"] / n)
        .sort_values("postings", ascending=False)
    )

    tab_skills, tab_trend, tab_table = st.tabs(["Skills in demand", "Over time", "Postings"])

    with tab_skills:
        if demand.empty:
            st.info("No skills found in these postings.")
        else:
            top = demand.head(30)
            chart = (
                alt.Chart(top)
                .mark_bar()
                .encode(
                    x=alt.X("share:Q", axis=alt.Axis(format="%"), title="Share of postings"),
                    y=alt.Y("skill:N", sort="-x", title=None, axis=alt.Axis(labelLimit=320)),
                    color=alt.Color("category:N", title="Category"),
                    tooltip=["skill", "category", "postings", alt.Tooltip("share:Q", format=".0%")],
                )
                .properties(height=max(300, 22 * len(top)))
            )
            st.altair_chart(chart, width="stretch")
            by_cat = demand.groupby("category")["postings"].sum().sort_values(ascending=False)
            st.caption("Mentions per category: " + ", ".join(f"{c} {v}" for c, v in by_cat.items()))

    with tab_trend:
        n_days = daily["day"].nunique() if not daily.empty else 0
        if n_days < 7:
            st.info(f"Only {n_days} day(s) of data so far. Trends become meaningful after a few weeks of daily runs.")
        live = daily[daily["role"] == role_key].groupby("day", as_index=False)["live_postings"].sum()
        if not live.empty:
            st.subheader("Live postings per day")
            st.altair_chart(
                alt.Chart(live).mark_line(point=True).encode(
                    x=alt.X("day:T", title=None), y=alt.Y("live_postings:Q", title="Postings")
                ),
                width="stretch",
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
                width="stretch",
            )

    with tab_table:
        search = st.text_input("Filter by title or company")
        table = view
        if search:
            mask = view["title"].str.contains(search, case=False, na=False, regex=False) | view[
                "company"
            ].str.contains(search, case=False, na=False, regex=False)
            table = view[mask]
        st.dataframe(
            table[["title", "company", "location", "seniority", "german", "remote", "first_seen", "days_seen", "url"]]
            .sort_values("first_seen", ascending=False),
            hide_index=True,
            width="stretch",
            column_config={"url": st.column_config.LinkColumn("link", display_text="open")},
        )
