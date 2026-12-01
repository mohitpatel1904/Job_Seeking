-- One row per posting (source + source_id), keeping the newest version of its payload
-- and the first and last time it was seen in a fetch.
select
    source,
    source_id,
    min(fetched_at) as first_seen,
    max(fetched_at) as last_seen,
    count(distinct cast(fetched_at as date)) as days_seen,
    arg_max(payload, fetched_at) as payload
from {{ source('jobmarket', 'raw_jobs') }}
group by source, source_id
