-- One row per retailer. The public name is what reports outside this warehouse use.
with newest_file as (

    select distinct on (resource_id)
        resource_id,
        row_count,
        malformed_count,
        header_is_standard,
        encoding,
        delimiter,
        nul_characters
    from {{ source('raw', 'files') }}
    where is_price_list
    order by resource_id, loaded_at desc

),

chains as (

    select
        resources.chain_id,
        min(resources.chain_name) as chain_name,
        count(*) as files,
        sum(files.row_count) as published_rows,
        sum(files.malformed_count) as malformed_rows,
        bool_and(files.header_is_standard) as header_is_standard,
        bool_and(files.encoding = 'utf-8') as encoding_is_standard,
        bool_and(files.delimiter = ';') as delimiter_is_standard,
        sum(files.nul_characters) as nul_characters
    from {{ ref('stg_resources') }} as resources
    inner join newest_file as files on resources.resource_id = files.resource_id
    group by resources.chain_id

)

select
    *,
    -- Not sorted by size or name, so that the number does not give away the retailer.
    'Chain ' || lpad(row_number() over (order by md5(chain_id))::text, 2, '0') as public_name
from chains
