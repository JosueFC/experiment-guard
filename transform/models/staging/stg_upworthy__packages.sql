with source as (

    select * from {{ source('upworthy', 'packages') }}

),

renamed as (

    select
        cast(column00 as bigint) as package_id,
        cast(clickability_test_id as varchar) as test_id,
        cast(created_at as timestamp) as created_at,
        cast(updated_at as timestamp) as updated_at,
        cast(test_week as bigint) as test_week,
        cast(impressions as bigint) as impressions,
        cast(clicks as bigint) as clicks,
        cast(first_place as boolean) as first_place,
        cast(winner as boolean) as winner,
        cast(headline as varchar) as headline,
        cast(eyecatcher_id as varchar) as eyecatcher_id,
        -- Derived, because the 03.12.2020 file predates the archive team's June
        -- 2024 report of faulty randomization and so has no flag column. It can
        -- live in staging because it depends only on created_at in the same row.
        -- The half-open upper bound keeps all of 2014-01-10.
        cast(created_at as timestamp) >= timestamp '2013-06-25 00:00:00'
            and cast(created_at as timestamp) < timestamp '2014-01-11 00:00:00'
            as problem
    from source

)

select * from renamed
