-- Assign every Ookla tile to the county that contains its centre point.
--
-- A plain "tiles join counties on st_contains(...)" would compare every tile with every
-- county (hundreds of thousands x 3,200) and be very slow. Instead:
--   1. Put each tile and each county on Uber's H3 hexagon grid (resolution 5, ~250 km2 cells).
--   2. Join tiles to counties only where they share a hexagon: a fast equality join.
--   3. Run the exact st_contains check only on those few candidate pairs.

with tiles as (

    select *,
           h3_point_to_cell(tile_point, 5)                          as h3_cell
    from {{ ref('stg_ookla_mobile_tiles') }}

),

county_cells as (

    -- one row per (county, hexagon that touches the county)
    select c.county_fips,
           c.county_geog,
           f.value::number                                          as h3_cell
    from {{ ref('stg_census_counties') }} c,
         lateral flatten(input => h3_coverage(c.county_geog, 5)) f

),

candidates as (

    select t.quarter_start, t.quadkey, t.tile_point,
           t.download_mbps, t.upload_mbps, t.latency_ms, t.tests, t.devices,
           cc.county_fips, cc.county_geog
    from tiles t
    join county_cells cc on t.h3_cell = cc.h3_cell

)

select quarter_start, quadkey, county_fips,
       download_mbps, upload_mbps, latency_ms, tests, devices
from candidates
where st_contains(county_geog, tile_point)
-- a point exactly on a shared border could match two counties: keep one
qualify row_number() over (partition by quarter_start, quadkey order by county_fips) = 1
