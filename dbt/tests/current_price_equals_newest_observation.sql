-- The compressed history must give back exactly the last observed price.
with newest as (
    select distinct on (chain_id, store_format, barcode)
        chain_id, store_format, barcode, regular_price
    from {{ ref('fct_price_observations') }}
    order by chain_id, store_format, barcode, observed_on desc
)

select newest.*
from newest
inner join {{ ref('fct_price_history') }} as history using (chain_id, store_format, barcode)
where history.is_current and history.regular_price <> newest.regular_price
