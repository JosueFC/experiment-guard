{{ config(materialized='table') }}

-- Materialized as a table for the same reason as fct_arms:
-- stg_upworthy__packages reads the raw CSV via a relative path, so a view would
-- fail when queried outside transform\ and would re-scan and re-aggregate the
-- CSV on every read. Persisting it at dbt build time gives Days 14 and 15 a
-- standalone summary table with fast reads.

with packages as (

    select * from {{ ref('stg_upworthy__packages') }}

),

aggregated as (

    select
        test_id,
        count(*) as n_arms,
        -- Cast explicitly so DuckDB stores bigint rather than hugeint.
        cast(sum(impressions) as bigint) as total_impressions,
        -- Flag the entire test if any arm falls in the problem window (safer
        -- than bool_and if a test ever straddles the boundary).
        bool_or(problem) as in_flagged_window,
        min(created_at) as first_created_at
    from packages
    group by test_id

),

final as (

    select
        test_id,
        n_arms,
        total_impressions,
        in_flagged_window,
        case
            when n_arms = 1 then 'single_arm'
            when n_arms = 2 then 'two_arm'
            else 'multi_arm'
        end as arm_design,
        first_created_at
    from aggregated

)

select * from final
