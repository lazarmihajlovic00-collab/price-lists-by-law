{#
  The rulebook as code. For every rule in the contract_rules seed:
    applies: when the rule can be checked at all
    broken:  when a row breaks it
  Text columns end with _text. Columns without the ending are already typed.
#}
{% macro contract_rules() %}
    {% set two_decimals = "'^\\d+\\.\\d{2}$'" %}
    {% set day_month_year = "'^\\d{2}-\\d{2}-\\d{4}$'" %}
    {{ return([
        {'id': 'category_code',
         'broken': "category_text !~ '^0?([1-9]|1\\d|2[0-5])$'"},
        {'id': 'barcode_13_digits',
         'broken': "barcode !~ '^\\d{13}$'"},
        {'id': 'date_format',
         'broken': "list_date_text !~ " ~ day_month_year},
        {'id': 'regular_price_format',
         'broken': "regular_price_text !~ " ~ two_decimals},
        {'id': 'unit_price_format',
         'broken': "unit_price_text !~ " ~ two_decimals},
        {'id': 'discount_price_format',
         'applies': "discount_price_text <> ''",
         'broken': "discount_price_text !~ " ~ two_decimals ~ " or discount_price = 0"},
        {'id': 'discount_date_format',
         'applies': "discount_start_text <> '' or discount_end_text <> ''",
         'broken': "discount_start_text !~ '^(\\d{2}-\\d{2}-\\d{4})?$' or discount_end_text !~ '^(\\d{2}-\\d{2}-\\d{4})?$'"},
        {'id': 'vat_rate_format',
         'broken': "vat_rate_text !~ '^\\d+$'"},
        {'id': 'list_type_value',
         'broken': "not list_type_is_standard"},
        {'id': 'barcode_check_digit',
         'applies': "barcode ~ '^\\d{13}$'",
         'broken': "not has_valid_barcode"},
        {'id': 'unit_price_compares',
         'applies': "package_size is not null and regular_price > 0 and unit_price > 0",
         'broken': "unit_price_is_copy"},
        {'id': 'unit_price_matches_unit',
         'applies': "package_size is not null and unit_size is not null and regular_price > 0 and unit_price > 0",
         'broken': "unit_price_is_copy"},
        {'id': 'discount_is_lower',
         'applies': "discount_price > 0",
         'broken': "discount_price >= regular_price"},
        {'id': 'discount_period_valid',
         'applies': "discount_price > 0",
         'broken': "discount_start is null or discount_end is null or discount_end < discount_start"},
        {'id': 'price_is_positive',
         'broken': "regular_price is null or regular_price <= 0"},
    ]) }}
{% endmacro %}
