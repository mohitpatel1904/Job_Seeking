-- One row per posting and skill, for the postings in jobs (Germany only).
select
    e.source,
    e.source_id,
    s.value ->> 'skill' as skill,
    s.value ->> 'category' as category
from {{ ref('int_postings_enriched') }} as e,
    json_each(e.skills_json) as s
where e.country = 'Germany'
