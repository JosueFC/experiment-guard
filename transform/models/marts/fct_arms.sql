{{ config(materialized='table') }}

-- Materialized as a table because stg_upworthy__packages is a view that reads
-- the raw CSV through a relative path. Storing the arm rows in DuckDB lets
-- downstream Python scripts and notebooks (Days 14 and 15) query this mart from
-- the repo root or any other folder without failing or re-reading the CSV.

with packages as (

    select * from {{ ref('stg_upworthy__packages') }}

),

final as (

    select
        package_id,
        test_id,
        impressions,
        clicks,
        -- Return NULL rather than 0.0 when impressions is 0 so an undefined
        -- click rate is never mistaken for an observed 0% rate.
        cast(clicks as double) / nullif(impressions, 0) as click_rate
    from packages

)

select * from final
