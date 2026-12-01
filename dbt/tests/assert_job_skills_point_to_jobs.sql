-- Fails if a skill row has no matching posting in jobs.
select s.source, s.source_id
from {{ ref('job_skills') }} as s
left join {{ ref('jobs') }} as j using (source, source_id)
where j.source_id is null
