-- One row per file, as listed on the portal in the newest run that still had it.
select distinct on (resource_id)
    resource_id,
    dataset_id as chain_id,
    publisher as chain_name,
    title as file_title,
    -- The query string holds access signatures and the portal title is free text, so neither
    -- helps to see that a file was renamed.
    split_part(url, '?', 1) as file_url,
    run_at as last_listed_at
from {{ source('raw', 'resources') }}
order by resource_id, run_at desc
