-- Slowly changing dimension type 2: one row per period in which a price did not change.
-- It is derived from the observations and not from a dbt snapshot, because a dbt snapshot can only
-- record the present, and here the past arrives inside today's file.
with changes as (

    select
        *,
        lag(regular_price) over product_days is distinct from regular_price as is_new_price,
        max(observed_on) over (partition by chain_id, store_format, barcode) as last_observed_on
    from {{ ref('fct_price_observations') }}
    window product_days as (partition by chain_id, store_format, barcode order by observed_on)

)

select
    md5(concat_ws('|', chain_id, store_format, barcode, observed_on)) as price_period_id,
    chain_id,
    store_format,
    barcode,
    regular_price,
    lag(regular_price) over product_periods as previous_price,
    -- First day the price was seen. With monthly snapshots the change itself may be up to a month
    -- older.
    observed_on as seen_from,
    lead(observed_on) over product_periods as replaced_on,
    lead(observed_on) over product_periods is null as is_current,
    last_observed_on
from changes
where is_new_price
window product_periods as (partition by chain_id, store_format, barcode order by observed_on)
