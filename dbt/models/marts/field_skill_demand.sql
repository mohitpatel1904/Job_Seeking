-- How often each skill is asked for inside each field, over the 30-day window.
-- share = postings in the field naming the skill / all postings in the field.
-- rank_in_role 1 is the most asked-for skill; ties are broken by skill name.
with postings as (
    select source, source_id, role
    from {{ ref('field_window_postings') }}
),

role_totals as (
    select role, count(*) as role_postings
    from postings
    group by role
),

skill_counts as (
    select
        p.role,
        s.skill,
        any_value(s.category) as category,
        count(distinct (p.source, p.source_id)) as postings
    from postings as p
    inner join {{ ref('job_skills') }} as s using (source, source_id)
    group by p.role, s.skill
)

select
    c.role,
    c.skill,
    c.category,
    c.postings,
    t.role_postings,
    cast(c.postings as double) / t.role_postings as share,
    row_number() over (partition by c.role order by c.postings desc, c.skill) as rank_in_role
from skill_counts as c
inner join role_totals as t using (role)
