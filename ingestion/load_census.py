"""
Load US county boundaries and population estimates from the Census Bureau to Snowflake:
    RAW.CENSUS_COUNTIES          (one row per county, boundary as WKT text)
    RAW.CENSUS_COUNTY_POPULATION (one row per county, latest population estimate)

Run from the repo root:
    python ingestion/load_census.py
"""

import os
import sys
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = REPO_ROOT / "data" / "raw" / "census"

COUNTIES_URL = "https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_us_county_500k.zip"
POP_URL = ("https://www2.census.gov/programs-surveys/popest/datasets/2020-2024/"
           "counties/totals/co-est2024-alldata.csv")


def download(url: str, name: str) -> Path:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    out = RAW_DIR / name
    if out.exists():
        print(f"  already downloaded: {name}")
        return out
    print(f"  downloading {url}")
    r = requests.get(url, timeout=120)
    if r.status_code != 200:
        sys.exit(f"Download failed ({r.status_code}): {url}\n"
                 "Check the Census site for the current file name and update the URL at the top of this script.")
    out.write_bytes(r.content)
    return out


def counties() -> pd.DataFrame:
    import geopandas as gpd

    gdf = gpd.read_file(download(COUNTIES_URL, "cb_2023_us_county_500k.zip"))
    gdf = gdf.to_crs(4326)  # Census uses NAD83; Snowflake GEOGRAPHY expects WGS84 lon/lat
    df = pd.DataFrame({
        "county_fips": gdf["GEOID"],
        "state_fips": gdf["STATEFP"],
        "county_name": gdf["NAMELSAD"],
        "state_abbr": gdf["STUSPS"],
        "state_name": gdf["STATE_NAME"],
        "land_area_m2": gdf["ALAND"],
        "geometry_wkt": gdf.geometry.to_wkt(),
    })
    print(f"  {len(df):,} counties")
    return df


def population() -> pd.DataFrame:
    raw = pd.read_csv(download(POP_URL, "co-est2024-alldata.csv"), encoding="latin-1", dtype=str)
    raw = raw[raw["SUMLEV"] == "050"]  # 050 = county rows (040 would be states)
    pop_col = sorted(c for c in raw.columns if c.startswith("POPESTIMATE"))[-1]
    df = pd.DataFrame({
        "county_fips": raw["STATE"].str.zfill(2) + raw["COUNTY"].str.zfill(3),
        "population": raw[pop_col].astype(int),
        "population_year": int(pop_col[-4:]),
    })
    print(f"  {len(df):,} county population rows ({pop_col})")
    return df


def load(df: pd.DataFrame, table: str) -> None:
    import snowflake.connector
    from snowflake.connector.pandas_tools import write_pandas

    conn = snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        role=os.environ.get("SNOWFLAKE_ROLE", "ACCOUNTADMIN"),
        warehouse=os.environ.get("SNOWFLAKE_WAREHOUSE", "AIHA_WH"),
        database=os.environ.get("SNOWFLAKE_DATABASE", "NET_QUALITY"),
        schema="RAW",
    )
    try:
        df = df.copy()
        df.columns = [c.upper() for c in df.columns]
        df["LOADED_AT"] = pd.Timestamp.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        ok, _, nrows, _ = write_pandas(conn, df, table_name=table, auto_create_table=True,
                                       overwrite=True, quote_identifiers=False)
        print(f"Snowflake load {table}: ok={ok}, rows={nrows:,}")
    finally:
        conn.close()


def main() -> None:
    load_dotenv(REPO_ROOT / ".env")
    print("Counties")
    load(counties(), "CENSUS_COUNTIES")
    print("Population")
    load(population(), "CENSUS_COUNTY_POPULATION")


if __name__ == "__main__":
    main()
