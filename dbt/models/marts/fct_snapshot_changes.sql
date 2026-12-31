-- Article 4 forbids changing a monthly snapshot after it was published. Every row here is a
-- snapshot whose content differs between two versions of the same file.
with versions as (

    select
        resource_id,
        store_format,
        list_date,
        fingerprint,
        row_count,
        first_seen_at,
        lag(fingerprint) over snapshot_versions as previous_fingerprint,
        lag(row_count) over snapshot_versions as previous_row_count
    from {{ source('raw', 'list_fingerprints') }}
    where list_type ~* '^(mese|месе)'
    window snapshot_versions as (
        partition by resource_id, store_format, list_type, list_date order by first_seen_at
    )

)

select
    resources.chain_id,
    versions.store_format,
    versions.list_date,
    versions.first_seen_at as changed_seen_at,
    versions.previous_row_count,
    versions.row_count
from versions
inner join {{ ref('stg_resources') }} as resources on versions.resource_id = resources.resource_id
where versions.previous_fingerprint <> versions.fingerprint
