import streamlit as st
import pandas as pd

from climate_core import (
    load_active_location_feeds,
    parse_hourly_df,
    parse_daily_7d_df,
    fetch_openmeteo_history,
    get_time_range_config,
    risk_color_rain,
    render_echarts_gauge,
)

zone, ward, loc, _, forecast_w, _, om_w, _ = load_active_location_feeds()
tr_cfg = get_time_range_config()

h_df = parse_hourly_df(om_w, forecast_w, temp_offset=loc["temp_offset"], rain_offset=loc["rain_offset"])
d7_df = parse_daily_7d_df(om_w, h_df, temp_offset=loc["temp_offset"], rain_offset=loc["rain_offset"])
hist_df = fetch_openmeteo_history(loc["lat"], loc["lon"], tr_cfg["start"], tr_cfg["end"]) if tr_cfg["mode"] == "historical" else pd.DataFrame()

horizon_h = 24 if tr_cfg["mode"] == "hourly" else 168
view_h = h_df.head(horizon_h)

if not hist_df.empty:
    total_rain = round(float(hist_df["Rainfall (mm)"].sum()), 1)
    peak_daily = round(float(hist_df["Rainfall (mm)"].max()), 1)
    max_prob = int(d7_df["Rain Prob (%)"].max()) if not d7_df.empty else 0
else:
    total_rain = round(float(view_h["Rainfall (mm)"].sum()), 1) if not view_h.empty else 0.0
    peak_daily = round(float(view_h["Rainfall (mm)"].max()), 1) if not view_h.empty else 0.0
    max_prob = int(view_h["Rain Prob (%)"].max()) if not view_h.empty else 0

if peak_daily >= 30.0:
    flood_status, flood_col = "Critical waterlogging", "red"
elif peak_daily >= 15.0:
    flood_status, flood_col = "High inundation", "orange"
elif total_rain >= 20.0:
    flood_status, flood_col = "Moderate runoff", "yellow"
else:
    flood_status, flood_col = "Normal drainage", "green"

# ── Compact 1-Row Small KPI Strip (16:9 Single-Screen Fit) ────────────────────
with st.grid(5, min_column_width=140, gap="small"):
    st.metric("Rain Prob (Peak)", f"{max_prob}%", delta="24h–7d", delta_color="red" if max_prob >= 70 else ("orange" if max_prob >= 40 else "green"), icon=":material/umbrella:", border=True, height="stretch")
    st.metric(f"Rain ({tr_cfg['label']})", f"{total_rain:.1f} mm", delta=f"Peak {peak_daily:.1f} mm", delta_color=risk_color_rain(peak_daily), icon=":material/water_drop:", border=True, height="stretch")
    st.metric("Rain Alert", "Downpour" if peak_daily >= 15 else "Normal", delta="15 mm thr.", delta_color="red" if peak_daily >= 15 else "green", icon=":material/thunderstorm:", border=True, height="stretch")
    st.metric("Waterlogging", flood_status.split()[0], delta=f"Drain: {loc['drainage_risk']}", delta_color=flood_col, icon=":material/flood:", border=True, height="stretch")
    st.metric("Active Scope", ward[:14], delta=zone.split(" - ")[-1][:14], delta_color="blue", icon=":material/location_on:", border=True, height="stretch")

# ── 16:9 Widescreen Side-by-Side Visuals (All Visuals on One Screen) ──────────
col_rain, col_side = st.columns([1.55, 1], gap="small")

with col_rain:
    with st.container(border=True, height="stretch"):
        if not hist_df.empty:
            st.subheader(f"Historical daily rainfall ({tr_cfg['label']})", anchor=False)
            hist_plot = hist_df[["DateLabel", "Rainfall (mm)"]].copy()
            hist_plot["Cumulative (mm)"] = hist_plot["Rainfall (mm)"].cumsum().round(1)
            st.echarts_chart(
                {
                    "tooltip": {"trigger": "axis"},
                    "legend": {"top": 0, "textStyle": {"color": "#cbd5e1", "fontSize": 10}},
                    "grid": {"left": 42, "right": 42, "top": 34, "bottom": 30},
                    "dataZoom": [{"type": "inside"}],
                    "dataset": {"source": hist_plot},
                    "xAxis": {"type": "category", "axisLabel": {"color": "#94a3b8", "fontSize": 10}},
                    "yAxis": [
                        {"type": "value", "name": "Daily mm", "axisLabel": {"color": "#94a3b8", "fontSize": 10}},
                        {"type": "value", "name": "Cum mm", "axisLabel": {"color": "#94a3b8", "fontSize": 10}},
                    ],
                    "series": [
                        {"type": "bar", "name": "Daily Rain", "encode": {"x": "DateLabel", "y": "Rainfall (mm)"}, "itemStyle": {"color": "#3b82f6"}},
                        {"type": "line", "name": "Cumulative", "yAxisIndex": 1, "smooth": True, "showSymbol": False, "encode": {"x": "DateLabel", "y": "Cumulative (mm)"}, "itemStyle": {"color": "#2dd4bf"}},
                    ],
                },
                height=420,
                alt="Historical daily and cumulative rainfall",
            )
        else:
            st.subheader(f"Rainfall & probability forecast ({tr_cfg['label']})", anchor=False)
            if not view_h.empty:
                rain_df = view_h[["TimeLabel", "Rainfall (mm)", "Rain Prob (%)"]].copy()
                st.echarts_chart(
                    {
                        "tooltip": {"trigger": "axis"},
                        "legend": {"top": 0, "textStyle": {"color": "#cbd5e1", "fontSize": 10}},
                        "grid": {"left": 42, "right": 42, "top": 34, "bottom": 30},
                        "dataZoom": [{"type": "inside"}],
                        "dataset": {"source": rain_df},
                        "xAxis": {"type": "category", "axisLabel": {"color": "#94a3b8", "fontSize": 10}},
                        "yAxis": [
                            {"type": "value", "name": "mm/h", "axisLabel": {"color": "#94a3b8", "fontSize": 10}},
                            {"type": "value", "name": "Prob %", "min": 0, "max": 100, "axisLabel": {"color": "#94a3b8", "fontSize": 10}},
                        ],
                        "series": [
                            {"type": "bar", "name": "Rainfall (mm)", "encode": {"x": "TimeLabel", "y": "Rainfall (mm)"}, "itemStyle": {"color": "#3b82f6"}},
                            {"type": "line", "name": "Rain Prob (%)", "yAxisIndex": 1, "smooth": True, "showSymbol": False, "encode": {"x": "TimeLabel", "y": "Rain Prob (%)"}, "itemStyle": {"color": "#2dd4bf"}},
                        ],
                    },
                    height=420,
                    alt="Hourly rainfall volume and precipitation probability forecast",
                )

with col_side:
    with st.container(border=True, height="stretch"):
        st.subheader("Probability gauge & basin risk", anchor=False)
        render_echarts_gauge(
            title="Peak Prob",
            value=max_prob,
            min_val=0,
            max_val=100,
            unit="%",
            segments=[(0.30, "#10b981"), (0.60, "#f59e0b"), (1.0, "#ef4444")],
            alt="Peak rainfall probability gauge",
            height=210,
        )
        ward_risk = pd.DataFrame([
            {"Basin / Ward": "Dhantoli (Nag Nadi)", "Threshold": "15 mm/3h", "Status": "Critical"},
            {"Basin / Ward": "Lakadganj (Pili Nadi)", "Threshold": "18 mm/3h", "Status": "Critical"},
            {"Basin / Ward": "Gandhi Bagh / Sitabuldi", "Threshold": "22 mm/3h", "Status": "High"},
            {"Basin / Ward": "Laxmi Nagar / Ambazari", "Threshold": "45 mm/3h", "Status": "Low"},
        ])
        st.dataframe(ward_risk, hide_index=True, height=185, width="stretch", alt="Waterlogging vulnerability by Nagpur drainage basin")
