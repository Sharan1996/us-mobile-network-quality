-- One row per county, boundary converted from WKT text to a GEOGRAPHY polygon.
-- A few Census boundaries are not "valid" by Snowflake's strict rules (e.g. self-touching edges):
-- the second try_to_geography(..., true) accepts those instead of dropping the county.

with parsed as (

    select
        county_fips,
        state_fips,
        county_name,
        state_abbr,
        state_name,
        land_area_m2 / 1e6                                       as land_area_km2,
        coalesce(try_to_geography(geometry_wkt),
                 try_to_geography(geometry_wkt, true))           as county_geog
    from {{ source('raw', 'census_counties') }}

)

select
    *,
    st_x(st_centroid(county_geog))                               as centroid_lon,
    st_y(st_centroid(county_geog))                               as centroid_lat
from parsed
where county_geog is not null
