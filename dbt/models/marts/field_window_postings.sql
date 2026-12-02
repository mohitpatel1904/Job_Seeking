-- Shared input for the field profiles: unique German tech postings that were
-- still live in the last 30 days. "Live" means last_seen is within 30 days of
-- the newest fetch in the raw data, so the window follows the data, not the clock.
-- Duplicates are removed inside the window: when the first copy of a job has
-- expired but a repost is still live, the repost counts once. Otherwise this
-- keeps the same posting as jobs.is_duplicate = false.
{{ config(materialized = 'ephemeral') }}

with newest as (
    select max(fetched_at) as newest_fetch
    from {{ source('jobmarket', 'raw_jobs') }}
),

live as (
    select j.*
    from {{ ref('jobs') }} as j
    cross join newest as n
    where j.last_seen >= n.newest_fetch - interval 30 day
)

select * exclude (is_duplicate)
from live
qualify row_number() over (
    partition by dedup_key
    order by first_seen, posted_at nulls last, source, source_id
) = 1
