{# Text to number or date. Anything that cannot be read becomes null, never an error. #}

{% macro parse_price(column) -%}
    {# 1234.50, 1234,50, 1.234,50 and 1,234.50 are all the same amount #}
    case
        when {{ column }} ~ '^\d+([.,]\d+)?$' then replace({{ column }}, ',', '.')::numeric
        when {{ column }} ~ '^\d{1,3}(\.\d{3})+,\d+$' then replace(replace({{ column }}, '.', ''), ',', '.')::numeric
        when {{ column }} ~ '^\d{1,3}(,\d{3})+\.\d+$' then replace({{ column }}, ',', '')::numeric
    end
{%- endmacro %}

{% macro parse_date(column) -%}
    {%- set iso -%}
        case
            when {{ column }} ~ '^\d{2}[-./]\d{2}[-./]\d{4}\.?$'
                then substr({{ column }}, 7, 4) || '-' || substr({{ column }}, 4, 2) || '-' || substr({{ column }}, 1, 2)
            when {{ column }} ~ '^\d{4}-\d{2}-\d{2}$' then {{ column }}
        end
    {%- endset -%}
    case when pg_input_is_valid({{ iso }}, 'date') then ({{ iso }})::date end
{%- endmacro %}

{# Weighted sum of all 13 digits is divisible by 10: weights 1, 3, 1, 3, ... #}
{% macro is_valid_ean13(column) -%}
    case
        when {{ column }} = '0000000000000' then false
        when {{ column }} ~ '^\d{13}$' then (
            {%- for position in range(1, 14) %}
            substr({{ column }}, {{ position }}, 1)::int * {{ 1 if position % 2 else 3 }}{{ ' +' if not loop.last }}
            {%- endfor %}
        ) % 10 = 0
        else false
    end
{%- endmacro %}
