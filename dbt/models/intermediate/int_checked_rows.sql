-- The rulebook applied to every row: one column per rule, null when the rule does not apply.
select
    rows.*,
    resources.chain_id,
    {% for rule in contract_rules() -%}
    {% if rule.applies is defined -%}
    case when {{ rule.applies }} then ({{ rule.broken }}) end as breaks_{{ rule.id }},
    {% else -%}
    ({{ rule.broken }}) as breaks_{{ rule.id }},
    {% endif -%}
    {% endfor -%}
    -- Rows that cannot be used at all, with the first reason. All other mistakes were repaired
    -- in staging or only limit what the row can be used for.
    case
        when coalesce(rows.regular_price, 0) <= 0 then 'no price'
        when rows.list_date is null then 'no list date'
        when rows.list_type is null then 'unknown list type'
        when rows.barcode = '' then 'no barcode'
    end as quarantine_reason
from {{ ref('stg_price_rows') }} as rows
inner join {{ ref('stg_resources') }} as resources on rows.resource_id = resources.resource_id
