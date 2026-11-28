"""
Download Ookla Speedtest mobile performance tiles for selected quarters, keep tiles
inside the United States (bounding boxes), and load them to Snowflake RAW.OOKLA_MOBILE_TILES.

Run from the repo root:
    python ingestion/load_ookla.py                         # default quarters, load to Snowflake
    python ingestion/load_ookla.py --quarters 2025-07-01 2026-07-01
    python ingestion/load_ookla.py --local                 # save parquet only, skip Snowflake

Data: Speedtest by Ookla Global Fixed and Mobile Network Performance Maps,
https://registry.opendata.aws/speedtest-global-performance/ (non-commercial use, attribution required).
"""

import argparse
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = REPO_ROOT / "data" / "raw" / "ookla"
URL = ("https://ookla-open-data.s3.amazonaws.com/parquet/performance/type=mobile/"
       "year={year}/quarter={q}/{start}_performance_mobile_tiles.parquet")

# Rough boxes around the US (lon_min, lon_max, lat_min, lat_max). The county join in dbt
# removes tiles from Canada, Mexico or the ocean that fall inside these boxes.
US_BOXES = [
    (-125.0, -66.5, 24.0, 49.5),   # contiguous US
    (-170.0, -129.0, 51.0, 71.5),  # Alaska
    (-161.0, -154.5, 18.5, 22.5),  # Hawaii
]


def quadkey_to_lonlat(quadkeys: pd.Series) -> tuple[np.ndarray, np.ndarray]:
    """Centre point of each zoom-16 web Mercator tile, decoded from its quadkey (vectorised)."""
    zoom = quadkeys.str.len().iloc[0]
    if not (quadkeys.str.len() == zoom).all():
        sys.exit("Quadkeys have mixed lengths; expected one zoom level.")
    digits = np.frombuffer("".join(quadkeys).encode(), dtype=np.uint8).reshape(-1, zoom) - 48
    weights = 1 << np.arange(zoom - 1, -1, -1, dtype=np.int64)
    x = ((digits & 1).astype(np.int64) * weights).sum(axis=1)
    y = (((digits >> 1) & 1).astype(np.int64) * weights).sum(axis=1)
    n = float(1 << zoom)
    lon = (x + 0.5) / n * 360.0 - 180.0
    lat = np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * (y + 0.5) / n))))
    return lon, lat


def download(quarter_start: str) -> Path:
    year, month = int(quarter_start[:4]), int(quarter_start[5:7])
    q = (month - 1) // 3 + 1
    url = URL.format(year=year, q=q, start=quarter_start)
    out = RAW_DIR / f"{quarter_start}_performance_mobile_tiles.parquet"
    if out.exists():
        print(f"  already downloaded: {out.name}")
        return out
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    print(f"  downloading {url}")
    with requests.get(url, stream=True, timeout=120) as r:
        if r.status_code == 404:
            sys.exit(f"Not found: {quarter_start}. That quarter may not be published yet; try an earlier one.")
        r.raise_for_status()
        with open(out, "wb") as f:
            for chunk in r.iter_content(chunk_size=8 * 1024 * 1024):
                f.write(chunk)
    print(f"  saved {out.stat().st_size / 1e6:,.0f} MB")
    return out


def load_quarter(quarter_start: str) -> pd.DataFrame:
    path = download(quarter_start)
    cols = ["quadkey", "avg_d_kbps", "avg_u_kbps", "avg_lat_ms", "tests", "devices"]
    df = pd.read_parquet(path, columns=cols)
    df["quadkey"] = df["quadkey"].astype(str)
    df["tile_lon"], df["tile_lat"] = quadkey_to_lonlat(df["quadkey"])
    in_us = np.zeros(len(df), dtype=bool)
    for lon_min, lon_max, lat_min, lat_max in US_BOXES:
        in_us |= df["tile_lon"].between(lon_min, lon_max) & df["tile_lat"].between(lat_min, lat_max)
    df = df[in_us].copy()
    df.insert(0, "quarter_start", quarter_start)
    print(f"  {quarter_start}: {len(df):,} tiles inside US boxes")
    return df


def load_to_snowflake(df: pd.DataFrame, table: str) -> None:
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
    parser = argparse.ArgumentParser()
    parser.add_argument("--quarters", nargs="+", default=["2025-04-01", "2026-04-01"],
                        help="quarter start dates (YYYY-MM-01). Default: Q2 2025 and Q2 2026")
    parser.add_argument("--local", action="store_true", help="download and filter only")
    args = parser.parse_args()
    load_dotenv(REPO_ROOT / ".env")

    frames = []
    for qs in args.quarters:
        print(f"Quarter {qs}")
        frames.append(load_quarter(qs))
    df = pd.concat(frames, ignore_index=True)

    if args.local:
        out = RAW_DIR / "us_mobile_tiles.parquet"
        df.to_parquet(out, index=False)
        print(f"Saved {len(df):,} rows to {out}")
    else:
        load_to_snowflake(df, "OOKLA_MOBILE_TILES")


if __name__ == "__main__":
    main()
