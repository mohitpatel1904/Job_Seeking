-- The first run kept about 6% of all postings as Data Engineering or AI/ML.
-- Far outside 1% to 25% means the title rules or the source broke.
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
  and (relevant / all_postings < 0.01 or relevant / all_postings > 0.25)
