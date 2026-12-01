-- On 30 Nov - 1 Dec 2026, German tech postings were about 20% of everything Arbeitnow listed.
-- Far outside 5% to 50% means the title rules, the country guess or the source broke.
-- Skipped when there are fewer than 1,000 postings (tests and first runs).
{{ config(severity = 'warn') }}

with counts as (
    select
        (select count(*) from {{ ref('stg_postings') }}) as all_postings,
        (select count(*) from {{ ref('jobs') }}) as relevant
)

select *, relevant / all_postings as share
from counts
where all_postings >= 1000
  and (relevant / all_postings < 0.05 or relevant / all_postings > 0.50)
