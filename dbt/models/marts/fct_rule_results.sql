-- One row per chain and rule: how many published rows were checked and how many broke the rule.
with counts as (

    select
        chain_id,
        {% for rule in contract_rules() -%}
        count(breaks_{{ rule.id }}) as checked_{{ rule.id }},
        count(*) filter (where breaks_{{ rule.id }}) as broken_{{ rule.id }}{{ ',' if not loop.last }}
        {% endfor %}
    from {{ ref('int_checked_rows') }}
    group by chain_id

),

per_rule as (

    {% for rule in contract_rules() -%}
    select
        chain_id,
        '{{ rule.id }}' as rule_id,
        checked_{{ rule.id }} as checked_rows,
        broken_{{ rule.id }} as broken_rows
    from counts
    {{ 'union all' if not loop.last }}
    {% endfor %}

)

select
    chain_id,
    rule_id,
    checked_rows,
    broken_rows,
    round(100.0 * broken_rows / nullif(checked_rows, 0), 2) as broken_pct
from per_rule
