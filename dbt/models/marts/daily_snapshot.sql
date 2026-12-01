-- How many unique relevant postings were live on each day we fetched.
with days as (
    select distinct cast(fetched_at as date) as day
    from {{ source('jobmarket', 'raw_jobs') }}
)

select
    d.day,
    j.role,
    j.country,
    count(*) as live_postings
from days as d
inner join {{ ref('jobs') }} as j
    on d.day between cast(j.first_seen as date) and cast(j.last_seen as date)
where not j.is_duplicate
group by d.day, j.role, j.country
