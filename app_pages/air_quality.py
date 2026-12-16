import streamlit as st
import pandas as pd

from climate_core import (
    load_active_location_feeds,
    compute_indian_cpcb_aqi,
    fetch_air_with_ts,
    get_key,
    render_echarts_gauge,
)
from gis_engine import fetch_sheet_aqi_stations

zone, ward, loc, _, _, air_w, _, _ = load_active_location_feeds()
air_comp = air_w.get("list", [{}])[0].get("components", {}) if air_w else {}
cpcb = compute_indian_cpcb_aqi(air_comp)

pm25 = round(float(air_comp.get("pm2_5", 0) or 0), 1)
pm10 = round(float(air_comp.get("pm10", 0) or 0), 1)
co_mg = round(float(air_comp.get("co", 0) or 0) / 1000.0, 2)
no2 = round(float(air_comp.get("no2", 0) or 0), 1)
so2 = round(float(air_comp.get("so2", 0) or 0), 1)
o3 = round(float(air_comp.get("o3", 0) or 0), 1)
aqi_val = cpcb["aqi"] if cpcb["aqi"] is not None else 0

# ── Compact 1-Row Small KPI Strip (16:9 Single-Screen Fit) ────────────────────
with st.grid(8, min_column_width=115, gap="small"):
    st.metric("CPCB AQI", f"{aqi_val if cpcb['aqi'] is not None else 'N/A'}", delta=cpcb["category"], delta_color=cpcb["delta_color"], icon=":material/air:", border=True, height="stretch")
    st.metric("PM2.5", f"{pm25} µg", delta=f"{pm25 - 60:+.0f} vs 60", delta_color="red" if pm25 > 60 else ("yellow" if pm25 > 30 else "green"), icon=":material/grain:", border=True, height="stretch")
    st.metric("PM10", f"{pm10} µg", delta=f"{pm10 - 100:+.0f} vs 100", delta_color="red" if pm10 > 100 else ("yellow" if pm10 > 50 else "green"), icon=":material/blur_on:", border=True, height="stretch")
    st.metric("Lead", cpcb["primary_pollutant"], delta=ward[:12], delta_color=cpcb["delta_color"], icon=":material/verified:", border=True, height="stretch")
    st.metric("CO", f"{co_mg:.2f} mg", delta="Lim 2.0", delta_color="red" if co_mg > 2.0 else "green", icon=":material/co2:", border=True, height="stretch")
    st.metric("NO2", f"{no2} µg", delta="Lim 80", delta_color="red" if no2 > 80 else ("yellow" if no2 > 40 else "green"), icon=":material/cloud:", border=True, height="stretch")
    st.metric("SO2", f"{so2} µg", delta="Lim 80", delta_color="red" if so2 > 80 else ("yellow" if so2 > 40 else "green"), icon=":material/science:", border=True, height="stretch")
    st.metric("O3", f"{o3} µg", delta="Lim 100", delta_color="red" if o3 > 100 else ("yellow" if o3 > 50 else "green"), icon=":material/wb_twilight:", border=True, height="stretch")

# ── 16:9 Widescreen Side-by-Side Visuals (All Visuals on One Screen) ──────────
col_bar, col_gauge = st.columns([1.5, 1], gap="small")

with col_bar:
    with st.container(border=True, height="stretch"):
        st.subheader("Pollutants vs CPCB 24-hour limits", anchor=False)
        pol_df = pd.DataFrame([
            {"Pollutant": "PM2.5", "Recorded": pm25, "Limit": 60},
            {"Pollutant": "PM10", "Recorded": pm10, "Limit": 100},
            {"Pollutant": "NO2", "Recorded": no2, "Limit": 80},
            {"Pollutant": "SO2", "Recorded": so2, "Limit": 80},
            {"Pollutant": "O3", "Recorded": o3, "Limit": 100},
        ])
        st.echarts_chart(
            {
                "tooltip": {"trigger": "axis"},
                "legend": {"top": 0, "textStyle": {"color": "#cbd5e1", "fontSize": 10}},
                "grid": {"left": 40, "right": 16, "top": 34, "bottom": 26},
                "dataset": {"source": pol_df},
                "xAxis": {"type": "category", "axisLabel": {"color": "#94a3b8", "fontSize": 10}},
                "yAxis": {"type": "value", "name": "µg/m³", "axisLabel": {"color": "#94a3b8", "fontSize": 10}},
                "series": [
                    {"type": "bar", "name": "Recorded (µg/m³)", "encode": {"x": "Pollutant", "y": "Recorded"}, "itemStyle": {"color": "#2dd4bf"}},
                    {"type": "line", "name": "CPCB Limit", "encode": {"x": "Pollutant", "y": "Limit"}, "lineStyle": {"type": "dashed"}, "itemStyle": {"color": "#ef4444"}},
                ],
            },
            height=420,
            alt="Recorded pollutant concentrations compared against CPCB 24-hour standards",
        )

with col_gauge:
    with st.container(border=True, height="stretch"):
        tab_g, tab_st = st.tabs(["CPCB NAQI Gauge", "Station-Wise AQI (8)"])
        with tab_g:
            render_echarts_gauge(
                title="Indian NAQI",
                value=aqi_val,
                min_val=0,
                max_val=500,
                unit="AQI",
                segments=[(0.10, "#10b981"), (0.20, "#84cc16"), (0.40, "#f59e0b"), (0.60, "#f97316"), (0.80, "#ef4444"), (1.0, "#991b1b")],
                alt="CPCB National Air Quality Index gauge from 0 to 500",
                height=205,
            )
            if cpcb["sub_indices"]:
                sub_df = pd.DataFrame([{"Pollutant": k, "Sub-Index": round(v, 1)} for k, v in cpcb["sub_indices"].items()])
                st.dataframe(sub_df, hide_index=True, height=160, width="stretch", alt="CPCB pollutant sub-index breakdown")
        with tab_st:
            stations_df = fetch_sheet_aqi_stations()
            if not stations_df.empty:
                api_key = get_key()
                st_rows = []
                for _, sr in stations_df.iterrows():
                    sa, _ = fetch_air_with_ts(float(sr["lat"]), float(sr["lon"]), api_key)
                    sc = sa.get("list", [{}])[0].get("components", {}) if sa else {}
                    scpcb = compute_indian_cpcb_aqi(sc)
                    st_rows.append({
                        "Station": sr["station_name"],
                        "CPCB AQI": scpcb["aqi"] if scpcb["aqi"] is not None else 0,
                        "Category": scpcb["category"],
                        "PM2.5": round(float(sc.get("pm2_5", 0) or 0), 1),
                        "PM10": round(float(sc.get("pm10", 0) or 0), 1),
                    })
                st.dataframe(pd.DataFrame(st_rows), hide_index=True, height=375, width="stretch", alt="Station-wise Nagpur CPCB AQI comparison")
            else:
                st.info("Station directory unavailable.")
