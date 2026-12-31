-- The same product, by barcode, in at least five chains: how far apart are the regular prices?
with newest as (

    select distinct on (rows.chain_id, rows.store_format, rows.barcode)
        rows.chain_id,
        rows.barcode,
        rows.category_code,
        rows.product_name,
        rows.regular_price
    from {{ ref('int_checked_rows') }} as rows
    where rows.quarantine_reason is null
        and rows.list_type = 'current'
        and rows.has_valid_barcode
        -- Codes that start with 2 or with zeros are numbers a shop gives itself.
        and rows.barcode !~ '^(2|0[24]|000)'
    order by rows.chain_id, rows.store_format, rows.barcode, rows.list_date desc, rows.regular_price desc

),

-- One price per chain, so that a chain with many formats does not count many times.
per_chain as (

    select
        chain_id,
        barcode,
        min(category_code) as category_code,
        min(product_name) as product_name,
        percentile_cont(0.5) within group (order by regular_price) as regular_price
    from newest
    group by chain_id, barcode

)

select
    barcode,
    mode() within group (order by category_code) as category_code,
    mode() within group (order by product_name) as product_name,
    count(*) as chains,
    min(regular_price)::numeric(12, 2) as lowest_price,
    percentile_cont(0.5) within group (order by regular_price)::numeric(12, 2) as median_price,
    max(regular_price)::numeric(12, 2) as highest_price,
    round((100 * (max(regular_price) / min(regular_price) - 1))::numeric, 1) as spread_pct,
    -- Three times the price is more often one barcode for a piece and for a box than a real
    -- difference. Such products stay visible, but should not be used for averages.
    max(regular_price) <= 3 * min(regular_price) as is_comparable
from per_chain
group by barcode
having count(*) >= 5
