-- Tech postings in Germany, one field each. Postings abroad or without a usable
-- location stay in int_postings_enriched but are not analysed.
-- A job reposted under a new id, or listed twice, shares a dedup_key;
-- the earliest one is kept and the rest are flagged.
select
    * exclude (skills_json),
    row_number() over (
        partition by dedup_key
        order by first_seen, posted_at nulls last, source, source_id
    ) > 1 as is_duplicate
from {{ ref('int_postings_enriched') }}
where country = 'Germany'
