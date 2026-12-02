-- Fails if field_skill_demand has two rows for one (role, skill)
-- or field_summary has two rows for one role.
select 'field_skill_demand' as model, role || ' / ' || skill as key, count(*) as n
from {{ ref('field_skill_demand') }}
group by role, skill
having count(*) > 1

union all

select 'field_summary', role, count(*)
from {{ ref('field_summary') }}
group by role
having count(*) > 1
