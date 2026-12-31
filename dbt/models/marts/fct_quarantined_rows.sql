-- Rows that no price model uses, with the reason and the original text.
select
    chain_id,
    resource_id,
    row_number,
    quarantine_reason,
    product_name,
    barcode,
    list_type_text,
    list_date_text,
    regular_price_text
from {{ ref('int_checked_rows') }}
where quarantine_reason is not null

union all

select
    resources.chain_id,
    malformed.resource_id,
    malformed.row_number,
    'wrong number of fields' as quarantine_reason,
    left(malformed.content, 200) as product_name,
    null as barcode,
    null as list_type_text,
    null as list_date_text,
    null as regular_price_text
from {{ source('raw', 'malformed_rows') }} as malformed
inner join {{ ref('stg_resources') }} as resources on malformed.resource_id = resources.resource_id
