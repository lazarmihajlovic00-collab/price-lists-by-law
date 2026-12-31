-- Every published row with typed columns next to the original text.
{{ config(materialized='table') }}

with typed as (

    select
        resource_id,
        row_number,
        product_name,
        nullif(brand, '') as brand,
        barcode,
        lower(unit) as unit,
        store_format,
        category as category_text,
        list_date as list_date_text,
        regular_price as regular_price_text,
        unit_price as unit_price_text,
        discount_price as discount_price_text,
        discount_start as discount_start_text,
        discount_end as discount_end_text,
        vat_rate as vat_rate_text,
        list_type as list_type_text,
        case when category ~ '^\d{1,2}$' then category::int end as category_code,
        {{ parse_date('list_date') }} as list_date,
        {{ parse_price('regular_price') }} as regular_price,
        {{ parse_price('unit_price') }} as unit_price,
        {{ parse_price('discount_price') }} as discount_price,
        {{ parse_date('discount_start') }} as discount_start,
        {{ parse_date('discount_end') }} as discount_end,
        {{ is_valid_ean13('barcode') }} as has_valid_barcode,
        -- MESEČNI_PRESEK or VAŽEĆI_CENOVNIK. Nearly everyone writes them without diacritics, and
        -- some with a space or in Cyrillic, so only the first letters decide.
        case
            when list_type ~* '^(mese|месе)' then 'monthly_snapshot'
            when list_type ~* '^(va[zž]e|важе)' then 'current'
        end as list_type,
        list_type in ('MESEČNI_PRESEK', 'VAŽEĆI_CENOVNIK', 'MESECNI_PRESEK', 'VAZECI_CENOVNIK')
            as list_type_is_standard
    from {{ source('raw', 'price_rows') }}

),

-- The standard has no column for the package size, but most names contain it: "JOGURT 500G".
-- Multipacks (6x1L), counts (20/1) and sums (180g+70g) are left out, their size is ambiguous.
sized as (

    select
        *,
        case
            when product_name !~* '\d ?[x*/] ?\d|\d ?\+ ?\d|\+'
                then regexp_match(
                    lower(product_name),
                    '(?:^|[^\d.,])(\d+(?:[.,]\d+)?) ?(kg|gr|g|ml|lit|l)(?:[^[:alnum:]]|$)'
                )
        end as size_parts
    from typed

),

in_kg_or_l as (

    select
        *,
        replace(size_parts[1], ',', '.')::numeric
        * case when size_parts[2] in ('kg', 'l', 'lit') then 1 else 0.001 end as raw_size
    from sized

)

select
    resource_id,
    row_number,
    product_name,
    brand,
    barcode,
    has_valid_barcode,
    unit,
    store_format,
    category_code,
    list_type,
    list_type_is_standard,
    list_date,
    regular_price,
    unit_price,
    discount_price,
    discount_start,
    discount_end,
    category_text,
    list_date_text,
    regular_price_text,
    unit_price_text,
    discount_price_text,
    discount_start_text,
    discount_end_text,
    vat_rate_text,
    list_type_text,
    -- Close to 1 kg or 1 l the two prices are equal anyway, so the row proves nothing.
    case when raw_size between 0.005 and 20 and abs(raw_size - 1) > 0.05 then raw_size end as package_size,
    coalesce(abs(unit_price - regular_price) < 0.015 or abs(unit_price - discount_price) < 0.015, false)
        as unit_price_is_copy
from in_kg_or_l
