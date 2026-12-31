-- One row per chain: does the file look right, and can it be used for what it was meant for?
with months as (

    select generate_series(
        date '{{ var("first_snapshot") }}',
        date_trunc('month', (select max(run_at) from {{ source('raw', 'fetches') }})),
        interval '1 month'
    )::date as snapshot_month

),

lists as (

    select
        chain_id,
        count(distinct list_date) filter (
            where list_type = 'monthly_snapshot' and list_date in (select snapshot_month from months)
        ) as snapshots_found,
        max(list_date) filter (where list_type = 'current') as current_list_date,
        round(100.0 * count(*) filter (where coalesce(unit_price, 0) = 0) / count(*), 2) as unit_price_unusable_pct,
        count(*) filter (where quarantine_reason is not null) as quarantined_rows
    from {{ ref('int_checked_rows') }}
    group by chain_id

),

rules as (

    select
        results.chain_id,
        count(*) filter (where rules.level = 'format' and results.broken_pct > 1) as format_rules_broken,
        max(results.broken_pct) filter (where results.rule_id = 'unit_price_compares')
            as unit_price_copied_pct,
        max(results.broken_pct) filter (where results.rule_id = 'unit_price_matches_unit')
            as unit_price_wrong_for_unit_pct
    from {{ ref('fct_rule_results') }} as results
    inner join {{ ref('contract_rules') }} as rules on results.rule_id = rules.rule_id
    group by results.chain_id

)

select
    chains.chain_id,
    chains.public_name,
    chains.published_rows,
    chains.header_is_standard and chains.encoding_is_standard and chains.delimiter_is_standard
    and chains.malformed_rows = 0 as file_is_standard,
    rules.format_rules_broken,
    rules.unit_price_copied_pct,
    rules.unit_price_wrong_for_unit_pct,
    lists.unit_price_unusable_pct,
    -- The unit price exists so that packages of different sizes can be compared.
    -- A few copies are mistakes in single products, more than 90 % is how the chain fills the column.
    -- That is not always against the rulebook: the unit may be a piece ("kom"). Only
    -- unit_price_wrong_for_unit_pct shows rows where the unit and the price contradict each other.
    case
        when lists.quarantined_rows = chains.published_rows then 'no usable rows'
        when lists.unit_price_unusable_pct > 90 then 'missing or unreadable'
        when rules.unit_price_copied_pct > 90 then 'copy of the shelf price'
        when rules.unit_price_copied_pct > 10 or lists.unit_price_unusable_pct > 10 then 'partly usable'
        else 'usable'
    end as unit_price_verdict,
    lists.snapshots_found,
    (select count(*) from months) as snapshots_required,
    lists.current_list_date,
    lists.quarantined_rows
from {{ ref('dim_chains') }} as chains
inner join lists on chains.chain_id = lists.chain_id
inner join rules on chains.chain_id = rules.chain_id
