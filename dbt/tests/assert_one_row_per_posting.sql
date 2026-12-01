-- Fails if a posting appears twice in jobs (source + source_id must be unique).
select source, source_id, count(*) as n
from {{ ref('jobs') }}
group by source, source_id
having count(*) > 1
