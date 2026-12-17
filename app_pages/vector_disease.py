from datetime import datetime
import streamlit as st
import pandas as pd

from climate_core import (
    load_active_location_feeds,
    parse_hourly_df,
    render_echarts_gauge,
)
from gis_engine import fetch_vbd_high_risk

zone, ward, loc, current_w, forecast_w, _, om_w, _ = load_active_location_feeds()

if not current_w:
    st.error("Unable to retrieve environmental data for vector risk modeling.", icon=":material/cloud_off:")
    st.stop()

main = current_w.get("main", {})
temp = round(float(main.get("temp", 0)) + loc["temp_offset"], 1)
humidity = int(main.get("humidity", 0))
h_df = parse_hourly_df(om_w, forecast_w, temp_offset=loc["temp_offset"], rain_offset=loc["rain_offset"])
total_rain = round(float(h_df.head(120)["Rainfall (mm)"].sum()), 1) if not h_df.empty else 0.0

temp_suit = max(0.0, min(1.0, 1.0 - abs(temp - 27.0) / 15.0))
hum_suit = min(1.0, humidity / 70.0)
rain_suit = min(1.0, total_rain / 25.0)
esi_score = round(((temp_suit * 0.4) + (hum_suit * 0.4) + (rain_suit * 0.2)) * 100)

if esi_score >= 70:
    esi_label, esi_col, adv_short = "High risk", "red", "Larvicide & fogging"
elif esi_score >= 40:
    esi_label, esi_col, adv_short = "Moderate risk", "orange", "Source reduction"
else:
    esi_label, esi_col, adv_short = "Low risk", "green", "Routine watch"

vbd_df = fetch_vbd_high_risk()
vbd_high_wards = int((vbd_df["vbd_hotspot_count"] >= 6).sum()) if not vbd_df.empty else 0

# ── Compact 1-Row Small KPI Strip (16:9 Single-Screen Fit) ────────────────────
with st.grid(5, min_column_width=135, gap="small"):
    st.metric("Temperature", f"{temp:.1f}°C", delta="Opt 24–30°C", delta_color="red" if 22 <= temp <= 32 else "green", icon=":material/thermostat:", border=True, height="stretch")
    st.metric("Humidity", f"{humidity}%", delta="Breed >60%", delta_color="red" if humidity >= 65 else ("yellow" if humidity >= 50 else "green"), icon=":material/humidity_percentage:", border=True, height="stretch")
    st.metric("5D Rain", f"{total_rain:.1f} mm", delta="Stagnation", delta_color="orange" if total_rain >= 15 else "green", icon=":material/water_drop:", border=True, height="stretch")
    st.metric("Suitability", f"{esi_score}/100", delta=esi_label, delta_color=esi_col, icon=":material/coronavirus:", border=True, height="stretch")
    st.metric("VBD Hotspots", f"{vbd_high_wards} wards", delta=adv_short, delta_color="red" if vbd_high_wards > 0 else "green", icon=":material/biotech:", border=True, height="stretch")

# ── 16:9 Widescreen 3-Column Visual Grid (All Visuals on One Screen) ──────────
col_epi, col_gauge, col_vbd = st.columns([1.25, 0.9, 1.2], gap="small")

with col_epi:
    with st.container(border=True, height="stretch"):
        st.subheader("Dengue & malaria vs rainfall", anchor=False)
        dates = pd.date_range(end=datetime.now(), periods=12, freq="ME")
        epi_df = pd.DataFrame({
            "Month": [d.strftime("%b %y") for d in dates],
            "Dengue": [12, 8, 5, 4, 9, 32, 110, 195, 240, 145, 60, 22],
            "Malaria": [18, 12, 8, 6, 11, 45, 88, 130, 155, 92, 42, 25],
            "Rainfall": [5, 2, 8, 12, 22, 180, 310, 280, 160, 45, 10, 2],
        })
        st.echarts_chart(
            {
                "tooltip": {"trigger": "axis"},
                "legend": {"top": 0, "textStyle": {"color": "#cbd5e1", "fontSize": 10}},
                "grid": {"left": 38, "right": 38, "top": 32, "bottom": 26},
                "dataset": {"source": epi_df},
                "xAxis": {"type": "category", "axisLabel": {"color": "#94a3b8", "fontSize": 10}},
                "yAxis": [
                    {"type": "value", "name": "Cases", "axisLabel": {"color": "#94a3b8", "fontSize": 10}},
                    {"type": "value", "name": "mm", "axisLabel": {"color": "#94a3b8", "fontSize": 10}},
                ],
                "series": [
                    {"type": "line", "name": "Dengue", "smooth": True, "encode": {"x": "Month", "y": "Dengue"}, "itemStyle": {"color": "#ef4444"}},
                    {"type": "line", "name": "Malaria", "smooth": True, "encode": {"x": "Month", "y": "Malaria"}, "itemStyle": {"color": "#f59e0b"}},
                    {"type": "bar", "name": "Rain (mm)", "yAxisIndex": 1, "encode": {"x": "Month", "y": "Rainfall"}, "itemStyle": {"color": "rgba(59, 130, 246, 0.30)"}},
                ],
            },
            height=380,
            alt="12-month Dengue and Malaria surveillance comparison against rainfall",
        )

with col_gauge:
    with st.container(border=True, height="stretch"):
        st.subheader("Suitability gauge", anchor=False)
        render_echarts_gauge(
            title="ESI Score",
            value=esi_score,
            min_val=0,
            max_val=100,
            unit="pts",
            segments=[(0.40, "#10b981"), (0.70, "#f59e0b"), (1.0, "#ef4444")],
            alt="Environmental suitability index gauge for vector-borne disease",
            height=315,
        )
        st.caption("40% Temp · 40% Humidity · 20% 5D Rain")

with col_vbd:
    with st.container(border=True, height="stretch"):
        st.subheader("Zone-wise NMC VBD hotspots", anchor=False)
        if not vbd_df.empty:
            v_view = vbd_df if zone == "All Nagpur (City Core)" else vbd_df[vbd_df["NAME OF ZONE"].str.contains(zone.split(" - ")[-1][:5], case=False, na=False)]
            if v_view.empty:
                v_view = vbd_df
            st.dataframe(
                v_view[["PRABHAG", "vbd_risk_level", "dengue_areas", "chikungunya_areas"]],
                hide_index=True,
                height=380,
                width="stretch",
                alt="Zone-wise NMC Dengue and Chikungunya high-risk areas",
            )
        else:
            st.info("NMC VBD surveillance sheet unavailable.")
