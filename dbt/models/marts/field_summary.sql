-- One row per field: size of the German market for it over the 30-day window,
-- how often German, remote work and each seniority level come up, how long
-- postings stay online, and the 10 most asked-for skills.
-- pct_* columns are percentages from 0 to 100.
-- days online = days from the posting date (or first fetch, if earlier) to the last fetch it was in.
with postings as (
    select * from {{ ref('field_window_postings') }}
),

profile as (
    select
        role,
        count(*) as postings,
        round(100.0 * avg(case when german = 'required' then 1 else 0 end), 1) as pct_german_required,
        round(100.0 * avg(case when coalesce(remote, false) then 1 else 0 end), 1) as pct_remote,
        round(100.0 * avg(case when seniority = 'intern' then 1 else 0 end), 1) as pct_intern,
        round(100.0 * avg(case when seniority = 'junior' then 1 else 0 end), 1) as pct_junior,
        round(100.0 * avg(case when seniority = 'senior' then 1 else 0 end), 1) as pct_senior,
        round(100.0 * avg(case when seniority = 'lead' then 1 else 0 end), 1) as pct_lead,
        round(100.0 * avg(case when seniority = 'not stated' then 1 else 0 end), 1) as pct_not_stated,
        median(date_diff('day', least(coalesce(posted_at, first_seen), first_seen), last_seen)) as median_days_online
    from postings
    group by role
),

top as (
    select role, string_agg(skill, ', ' order by rank_in_role) as top_skills
    from {{ ref('field_skill_demand') }}
    where rank_in_role <= 10
    group by role
)

select p.*, t.top_skills
from profile as p
left join top as t using (role)
