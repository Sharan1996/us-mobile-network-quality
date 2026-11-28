# US Mobile Network Quality

Where is US mobile internet slow, and is the urban vs rural gap closing?
County-level analysis of Ookla Speedtest data, modeled in dbt on Snowflake, with an interactive Streamlit app.

## Architecture

```
Ookla mobile speed tiles (AWS open data) ─┐
Census county boundaries                  ─┼─▶ Python ─▶ Snowflake RAW
Census county population                  ─┘                 │
                                                             ▼ dbt
   staging       clean each source; kbps → Mbps; WKT → GEOGRAPHY
   intermediate  tiles → counties: H3 hexagon pre-join + exact ST_CONTAINS
   marts         dim_county · fct_county_network_quality (county × quarter)
                                                             │
                                                             ▼
                                Streamlit: map, urban vs rural gap, slowest counties, county lookup
```

## Key techniques
- **Geospatial SQL in Snowflake:** `TO_GEOGRAPHY`, `ST_MAKEPOINT`, `ST_CONTAINS`, `ST_CENTROID`.
- **H3 spatial indexing** (`H3_POINT_TO_CELL`, `H3_COVERAGE`) turns a slow point-in-polygon cross join into a fast equality join.
- **Test-weighted averages**, so a tile with 500 speed tests counts more than a tile with 1.
- **dbt tests:** keys, relationships, a plausible-range test that catches unit errors, and a coverage warning.

## Findings
_To be added after the first run._

## Data sources and licenses
- Speedtest® by Ookla® Global Fixed and Mobile Network Performance Maps. Based on analysis by Ookla of Speedtest Intelligence® data. Provided by Ookla via the Registry of Open Data on AWS. Ookla trademarks used under license. Non-commercial use.
- US Census Bureau: 2023 cartographic boundary files (counties, 1:500k) and county population estimates.

## How to run
See [RUN_STEPS.md](RUN_STEPS.md).
