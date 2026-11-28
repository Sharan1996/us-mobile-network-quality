"""
US Mobile Network Quality: Streamlit app on top of the dbt marts in Snowflake.

Run from the repo root:
    streamlit run app/app.py
"""

import os
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import pydeck as pdk
import streamlit as st
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(REPO_ROOT / ".env")

st.set_page_config(page_title="US Mobile Network Quality", layout="wide")


# ---------- data ----------

@st.cache_resource
def get_connection():
    import snowflake.connector
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        role=os.environ.get("SNOWFLAKE_ROLE", "ACCOUNTADMIN"),
        warehouse=os.environ.get("SNOWFLAKE_WAREHOUSE", "AIHA_WH"),
        database=os.environ.get("SNOWFLAKE_DATABASE", "NET_QUALITY"),
        schema="MARTS",
    )


@st.cache_data(ttl=3600)
def load_data() -> pd.DataFrame:
    sql = """
        select f.county_fips, f.quarter_start, f.quarter_label,
               f.tests, f.devices, f.tiles,
               f.avg_download_mbps, f.avg_upload_mbps, f.avg_latency_ms,
               f.slow_test_share, f.download_yoy_pct,
               d.county_label, d.state_abbr, d.state_name, d.population,
               d.people_per_sqmi, d.density_class, d.centroid_lon, d.centroid_lat
        from fct_county_network_quality f
        join dim_county d on f.county_fips = d.county_fips
    """
    df = get_connection().cursor().execute(sql).fetch_pandas_all()
    df.columns = [c.lower() for c in df.columns]
    df["quarter_start"] = pd.to_datetime(df["quarter_start"])
    return df


def weighted(df: pd.DataFrame, col: str) -> float:
    """Average of a per-county metric, weighted by number of speed tests."""
    return float(np.average(df[col], weights=df["tests"])) if len(df) else float("nan")


def speed_color(mbps: pd.Series) -> list:
    """Red (slow) -> amber -> green (fast), scaled between 10 and 150 Mbps."""
    t = ((mbps.clip(10, 150) - 10) / 140).to_numpy()
    red, amber, green = np.array([227, 73, 72]), np.array([237, 161, 0]), np.array([27, 175, 122])
    low = red + (amber - red) * (t[:, None] / 0.5)
    high = amber + (green - amber) * ((t[:, None] - 0.5) / 0.5)
    rgb = np.where(t[:, None] < 0.5, low, high).astype(int)
    return [list(c) + [190] for c in rgb]


df = load_data()

# ---------- sidebar filters ----------

quarters = sorted(df["quarter_label"].unique(), key=lambda q: (q[-4:], q[1]))
st.sidebar.header("Filters")
quarter = st.sidebar.selectbox("Quarter", quarters, index=len(quarters) - 1)
states = st.sidebar.multiselect("State", sorted(df["state_abbr"].unique()))
classes = st.sidebar.multiselect("Area type", ["Urban", "Suburban", "Small town", "Rural"])
min_tests = st.sidebar.slider("Minimum speed tests per county", 0, 1000, 100, step=50,
                              help="Hides counties with too few tests for a reliable average.")

view = df[df["quarter_label"] == quarter]
if states:
    view = view[view["state_abbr"].isin(states)]
if classes:
    view = view[view["density_class"].isin(classes)]
view = view[view["tests"] >= min_tests]

prior = None
q_start = view["quarter_start"].max() if len(view) else None
if q_start is not None:
    prior_rows = df[(df["quarter_start"] == q_start - pd.DateOffset(years=1))
                    & df["county_fips"].isin(view["county_fips"])]
    prior = prior_rows if len(prior_rows) else None

# ---------- header + KPIs ----------

st.title("US Mobile Network Quality")
st.caption(f"Mobile download speed, upload speed and latency by county · {quarter} · "
           "Speedtest® by Ookla® Global Fixed and Mobile Network Performance Maps, "
           "based on analysis by Ookla of Speedtest Intelligence® data. Ookla trademarks used under license.")

k1, k2, k3, k4 = st.columns(4)
dl = weighted(view, "avg_download_mbps")
dl_prev = weighted(prior, "avg_download_mbps") if prior is not None else None
k1.metric("Avg download", f"{dl:,.0f} Mbps",
          f"{(dl / dl_prev - 1):+.0%} vs a year ago" if dl_prev else None)
k2.metric("Avg upload", f"{weighted(view, 'avg_upload_mbps'):,.0f} Mbps")
k3.metric("Avg latency", f"{weighted(view, 'avg_latency_ms'):,.0f} ms")
k4.metric("Tests in slow tiles (<25 Mbps)", f"{weighted(view, 'slow_test_share'):.0%}")

# ---------- map ----------

st.subheader("Download speed by county")
map_df = view.assign(
    color=speed_color(view["avg_download_mbps"]),
    radius=np.sqrt(view["population"].fillna(1000)) * 60,
    dl=view["avg_download_mbps"].round(0),
    lat_ms=view["avg_latency_ms"].round(0),
)
st.pydeck_chart(pdk.Deck(
    map_style=None,
    initial_view_state=pdk.ViewState(latitude=38.5, longitude=-96.5, zoom=3.3),
    layers=[pdk.Layer(
        "ScatterplotLayer", data=map_df,
        get_position="[centroid_lon, centroid_lat]",
        get_fill_color="color", get_radius="radius",
        radius_min_pixels=2, radius_max_pixels=30, pickable=True,
    )],
    tooltip={"text": "{county_label}\n{dl} Mbps down · {lat_ms} ms\n{density_class}, pop {population}"},
))
st.caption("Each circle is a county, sized by population. Red = slow, green = fast (10 to 150+ Mbps).")

# ---------- urban vs rural ----------

left, right = st.columns(2)

with left:
    st.subheader("Urban vs rural gap")
    order = ["Urban", "Suburban", "Small town", "Rural"]
    rows = []
    for label, part in [(quarter, view)] + ([("A year earlier", prior)] if prior is not None else []):
        for cls in order:
            sub = part[part["density_class"] == cls]
            if len(sub):
                rows.append({"Area type": cls, "Period": label,
                             "Avg download (Mbps)": weighted(sub, "avg_download_mbps")})
    gap = pd.DataFrame(rows)
    if len(gap):
        fig = px.bar(gap, x="Area type", y="Avg download (Mbps)", color="Period", barmode="group",
                     category_orders={"Area type": order},
                     color_discrete_sequence=["#2a78d6", "#9fb8d9"])
        fig.update_layout(height=340, margin=dict(l=0, r=0, t=10, b=0), legend_title_text="")
        st.plotly_chart(fig, use_container_width=True)

with right:
    st.subheader("Slowest counties")
    slow = (view.sort_values("avg_download_mbps")
                .head(15)[["county_label", "density_class", "avg_download_mbps", "avg_latency_ms", "tests"]]
                .rename(columns={"county_label": "County", "density_class": "Area type",
                                 "avg_download_mbps": "Download (Mbps)",
                                 "avg_latency_ms": "Latency (ms)", "tests": "Tests"}))
    st.dataframe(slow.round(1), hide_index=True, use_container_width=True, height=340)

# ---------- county lookup ----------

st.subheader("Look up a county")
county = st.selectbox("County", sorted(df["county_label"].unique()), index=None,
                      placeholder="Type a county name, e.g. Kent County, MI")
if county:
    hist = df[df["county_label"] == county].sort_values("quarter_start")
    c1, c2, c3 = st.columns(3)
    latest = hist.iloc[-1]
    c1.metric("Download", f"{latest.avg_download_mbps:,.0f} Mbps",
              f"{latest.download_yoy_pct:+.0%} YoY" if pd.notna(latest.download_yoy_pct) else None)
    c2.metric("Latency", f"{latest.avg_latency_ms:,.0f} ms")
    c3.metric("Area type", latest.density_class)
    st.dataframe(hist[["quarter_label", "avg_download_mbps", "avg_upload_mbps", "avg_latency_ms", "tests"]]
                 .rename(columns={"quarter_label": "Quarter", "avg_download_mbps": "Download (Mbps)",
                                  "avg_upload_mbps": "Upload (Mbps)", "avg_latency_ms": "Latency (ms)",
                                  "tests": "Tests"}).round(1),
                 hide_index=True, use_container_width=True)

st.divider()
st.caption("Pipeline: Python → Snowflake → dbt (staging, H3 + ST_CONTAINS spatial join, marts, tests) → Streamlit. "
           "County boundaries and population: US Census Bureau. Area type uses people per square mile "
           "(Urban ≥ 1,000 · Suburban ≥ 250 · Small town ≥ 50 · Rural < 50).")
