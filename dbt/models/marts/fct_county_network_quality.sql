-- One row per county per quarter: mobile network quality from Ookla speed tests.
-- Averages are weighted by number of tests, so a tile with 500 tests counts more than a tile with 1.

with tiles as (

    select * from {{ ref('int_tiles_with_county') }}

),

per_quarter as (

    select
        county_fips,
        quarter_start,
        count(*)                                                     as tiles,
        sum(tests)                                                   as tests,
        sum(devices)                                                 as devices,
        sum(download_mbps * tests) / sum(tests)                      as avg_download_mbps,
        sum(upload_mbps   * tests) / sum(tests)                      as avg_upload_mbps,
        sum(latency_ms    * tests) / sum(tests)                      as avg_latency_ms,
        sum(case when download_mbps < 25 then tests else 0 end) / sum(tests)
                                                                     as slow_test_share
    from tiles
    group by county_fips, quarter_start

),

with_prior_year as (

    select *,
           lag(avg_download_mbps) over (partition by county_fips order by quarter_start) as prev_download_mbps,
           lag(quarter_start)     over (partition by county_fips order by quarter_start) as prev_quarter_start
    from per_quarter

)

select
    county_fips || '-' || to_char(quarter_start, 'YYYY-MM')          as county_quarter_id,
    county_fips,
    quarter_start,
    'Q' || quarter(quarter_start) || ' ' || year(quarter_start)      as quarter_label,
    tiles,
    tests,
    devices,
    avg_download_mbps,
    avg_upload_mbps,
    avg_latency_ms,
    slow_test_share,
    case when datediff('month', prev_quarter_start, quarter_start) = 12
         then avg_download_mbps / nullif(prev_download_mbps, 0) - 1
    end                                                              as download_yoy_pct
from with_prior_year
