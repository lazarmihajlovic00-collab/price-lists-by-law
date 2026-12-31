-- The seed describes the rules and the macro implements them. Neither may be missing.
with implemented as (
    {% for rule in contract_rules() -%}
    select '{{ rule.id }}' as rule_id {{ 'union all' if not loop.last }}
    {% endfor %}
)

select rule_id
from implemented
full join {{ ref('contract_rules') }} as described using (rule_id)
where implemented.rule_id is null or described.rule_id is null
