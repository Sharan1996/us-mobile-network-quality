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

## Findings (latest quarter, counties with ≥ 100 speed tests)

- **US mobile download averages 312 Mbps, up 8% year over year**, consistent with continued 5G rollout.
- **The urban vs rural gap is smaller than expected: 350 vs 321 Mbps (about 8%).**
  Caveat: Ookla data only covers places where someone ran a test. Rural tests come mostly from
  towns and highways, and areas with no signal produce no tests, so the true rural gap is likely larger.
- **The slowest county is Ashe County, NC at 11.3 Mbps** (74 ms latency, 414 tests), about 28x slower
  than the national average. Mountainous Blue Ridge terrain is a likely factor.
- **Speeds vary far more between counties than between area types**: the biggest gaps are local
  (terrain, tower density), not simply urban vs rural.
![App screenshot](app/App_screenshot.png)


## Data sources and licenses
- Speedtest® by Ookla® Global Fixed and Mobile Network Performance Maps. Based on analysis by Ookla of Speedtest Intelligence® data. Provided by Ookla via the Registry of Open Data on AWS. Ookla trademarks used under license. Non-commercial use.
- US Census Bureau: 2023 cartographic boundary files (counties, 1:500k) and county population estimates.

## How to run
See [RUN_STEPS.md](RUN_STEPS.md).
