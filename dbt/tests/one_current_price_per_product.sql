select chain_id, store_format, barcode
from {{ ref('fct_price_history') }}
group by chain_id, store_format, barcode
having count(*) filter (where is_current) <> 1
