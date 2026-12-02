-- Fails if a share is outside 0 to 1, a skill count is larger than its field,
-- or role_postings does not match the postings count in field_summary.
select d.role, d.skill, d.share, d.postings, d.role_postings, f.postings as summary_postings
from {{ ref('field_skill_demand') }} as d
left join {{ ref('field_summary') }} as f using (role)
where d.share <= 0
   or d.share > 1
   or d.postings > d.role_postings
   or f.postings is null
   or f.postings <> d.role_postings
