-- The regular price of a product in one store format on one day.
-- Raw keeps only the newest file, so this table must not be rebuilt from it: every run adds the
-- current list of the day. Monthly snapshots inside the files fill the months before the first run.
{{
    config(
        materialized='incremental',
        unique_key=['chain_id', 'store_format', 'barcode', 'observed_on'],
        incremental_strategy='merge',
        full_refresh=false,
        unlogged=false
    )
}}

select
    chain_id,
    store_format,
    barcode,
    list_date as observed_on,
    -- Article 4: when stores of one price list have different prices, the highest one counts.
    max(regular_price) as regular_price,
    bool_or(list_type = 'monthly_snapshot') as from_snapshot
from {{ ref('int_checked_rows') }}
where quarantine_reason is null
group by chain_id, store_format, barcode, list_date
