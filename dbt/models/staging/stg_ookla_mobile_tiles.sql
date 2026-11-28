-- One row per Ookla tile per quarter, with speeds converted from kbps to Mbps
-- and the tile centre as a Snowflake GEOGRAPHY point.

select
    to_date(quarter_start)                    as quarter_start,
    quadkey,
    tile_lon,
    tile_lat,
    st_makepoint(tile_lon, tile_lat)          as tile_point,
    avg_d_kbps / 1000.0                       as download_mbps,
    avg_u_kbps / 1000.0                       as upload_mbps,
    avg_lat_ms                                as latency_ms,
    tests,
    devices
from {{ source('raw', 'ookla_mobile_tiles') }}
where tests > 0
