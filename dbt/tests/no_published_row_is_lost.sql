-- Reconciliation: rows in the files = rows used in the price models + rows in quarantine.
with counts as (
    select
        (select sum(published_rows + malformed_rows) from {{ ref('dim_chains') }}) as published,
        (select count(*) from {{ ref('int_checked_rows') }} where quarantine_reason is null) as used,
        (select count(*) from {{ ref('fct_quarantined_rows') }}) as quarantined
)

select * from counts where published <> used + quarantined
