import streamlit as st

from climate_core import (
    load_active_location_feeds,
    parse_hourly_df,
    compute_indian_cpcb_aqi,
    evaluate_imd_heat,
)

zone, ward, loc, current_w, forecast_w, air_w, om_w, _ = load_active_location_feeds()

if not current_w:
    st.error("Unable to retrieve live telemetry for the selected location.", icon=":material/cloud_off:")
    st.stop()

main = current_w.get("main", {})
temp = round(float(main.get("temp", 0)) + loc["temp_offset"], 1)
feels = round(float(main.get("feels_like", 0)) + loc["temp_offset"], 1)
humidity = int(main.get("humidity", 0))

h_df = parse_hourly_df(om_w, forecast_w, temp_offset=loc["temp_offset"], rain_offset=loc["rain_offset"])
temp_trend = h_df.head(24)["Temperature (°C)"].tolist() if not h_df.empty else [temp]
rain_total = round(float(h_df.head(120)["Rainfall (mm)"].sum()), 1) if not h_df.empty else 0.0
rain_peak_3h = round(float(h_df.head(120)["Rainfall (mm)"].rolling(3).sum().max() or 0.0), 1) if len(h_df) >= 3 else 0.0
rain_trend = h_df.head(24)["Rainfall (mm)"].tolist() if not h_df.empty else [rain_total]

air_comp = air_w.get("list", [{}])[0].get("components", {}) if air_w else {}
cpcb = compute_indian_cpcb_aqi(air_comp)
aqi_val = cpcb["aqi"] if cpcb["aqi"] is not None else 0

heat_meta = evaluate_imd_heat(temp)
heat_score = round(max(0, min(100, ((max(temp, feels) - 22.0) / 26.0) * 100)))
if heat_score >= 70:
    heat_level, heat_col = "Severe", "red"
elif heat_score >= 50:
    heat_level, heat_col = "High", "orange"
elif heat_score >= 35:
    heat_level, heat_col = "Moderate", "yellow"
else:
    heat_level, heat_col = "Low", "green"

air_score = round(max(0, min(100, (aqi_val / 300.0) * 100)))

drain_base = {"Low": 8, "Moderate": 18, "High": 32, "Critical": 45}.get(loc["drainage_risk"], 18)
rain_load = min(55, (rain_peak_3h * 1.5) + (rain_total * 0.35))
flood_score = round(max(0, min(100, drain_base + rain_load)))
if flood_score >= 70:
    flood_level, flood_col = "Critical", "red"
elif flood_score >= 45:
    flood_level, flood_col = "High", "orange"
elif flood_score >= 28:
    flood_level, flood_col = "Moderate", "yellow"
else:
    flood_level, flood_col = "Low", "green"

temp_suit = max(0.0, min(1.0, 1.0 - abs(temp - 27.0) / 15.0))
hum_suit = min(1.0, humidity / 70.0)
rain_suit = min(1.0, rain_total / 25.0)
vector_score = round(((temp_suit * 0.4) + (hum_suit * 0.4) + (rain_suit * 0.2)) * 100)
if vector_score >= 70:
    vector_level, vector_col = "High", "red"
elif vector_score >= 40:
    vector_level, vector_col = "Moderate", "orange"
else:
    vector_level, vector_col = "Low", "green"

dryness = max(0.0, (70.0 - humidity) / 50.0)
rain_deficit = max(0.0, 1.0 - (rain_total / 20.0))
heat_evap = max(0.0, (temp - 25.0) / 20.0)
scarcity_score = round(max(5, min(100, ((dryness * 0.45) + (rain_deficit * 0.35) + (heat_evap * 0.20)) * 100)))

active_alerts = []
if heat_score >= 50:
    active_alerts.append("High Heat")
if aqi_val > 100:
    active_alerts.append("Elevated AQI")
if flood_score >= 45:
    active_alerts.append("Flood / Drainage")
if vector_score >= 40:
    active_alerts.append("Vector Risk")
alert_count = len(active_alerts)
alert_col = "red" if alert_count >= 3 else ("orange" if alert_count == 2 else ("yellow" if alert_count == 1 else "green"))
alert_desc = ", ".join(active_alerts) if active_alerts else "All clear"

# ── Compact 1-Row Small KPI Strip (16:9 Single-Screen Fit) ────────────────────
with st.grid(6, min_column_width=130, gap="small"):
    st.metric("Temperature", f"{temp:.1f}°C", delta=f"Feels {feels:.1f}°C", delta_color=heat_meta["delta_color"], icon=":material/thermostat:", border=True, height="stretch")
    st.metric("CPCB AQI", f"{aqi_val if cpcb['aqi'] is not None else 'N/A'}", delta=f"{cpcb['category']}", delta_color=cpcb["delta_color"], icon=":material/air:", border=True, height="stretch")
    st.metric("Heat Risk", heat_level, delta=f"{heat_score}/100 · IMD", delta_color=heat_col, icon=":material/local_fire_department:", border=True, height="stretch")
    st.metric("Flood Risk", flood_level, delta=f"Drain: {loc['drainage_risk']}", delta_color=flood_col, icon=":material/flood:", border=True, height="stretch")
    st.metric("Vector Risk", vector_level, delta=f"{vector_score}/100", delta_color=vector_col, icon=":material/coronavirus:", border=True, height="stretch")
    st.metric("Alerts", f"{alert_count:02d}", delta=alert_desc[:18], delta_color=alert_col, icon=":material/notifications_active:", border=True, height="stretch")


def _bar_color(score: int) -> str:
    if score >= 70:
        return "#ef4444"
    if score >= 35:
        return "#f59e0b"
    return "#10b981"


risk_items = [
    ("Water scarcity", scarcity_score),
    ("Vector-borne diseases", vector_score),
    ("Urban flooding", flood_score),
    ("Air pollution", air_score),
    ("Heat stress", heat_score),
]

# ── 16:9 Side-by-Side Visuals (Risk Assessment + 24h Outlook) ─────────────────
col_risk, col_trend = st.columns([1.1, 1.35], gap="small")

with col_risk:
    with st.container(border=True, height="stretch"):
        st.subheader("Integrated risk assessment (0–100)", anchor=False)
        categories = [name for name, _ in risk_items]
        bar_data = [
            {"value": score, "itemStyle": {"color": _bar_color(score), "borderRadius": 6}}
            for _, score in risk_items
        ]
        st.echarts_chart(
            {
                "tooltip": {"trigger": "axis", "axisPointer": {"type": "none"}, "formatter": "{b}: {c}/100"},
                "grid": {"left": 145, "right": 58, "top": 12, "bottom": 12},
                "xAxis": {"type": "value", "min": 0, "max": 100, "show": False},
                "yAxis": {
                    "type": "category",
                    "data": categories,
                    "axisLine": {"show": False},
                    "axisTick": {"show": False},
                    "axisLabel": {"color": "#e2edf8", "fontSize": 12, "fontWeight": 500},
                },
                "series": [
                    {
                        "type": "bar",
                        "data": bar_data,
                        "barWidth": 13,
                        "showBackground": True,
                        "backgroundStyle": {"color": "rgba(148, 163, 184, 0.14)", "borderRadius": 6},
                        "label": {
                            "show": True,
                            "position": "right",
                            "formatter": "{c}/100",
                            "color": "#cbd5e1",
                            "fontSize": 11,
                            "fontWeight": 600,
                        },
                    }
                ],
            },
            height=335,
            alt="Integrated risk assessment bars for heat stress, air pollution, urban flooding, vector-borne diseases, and water scarcity",
        )

with col_trend:
    with st.container(border=True, height="stretch"):
        st.subheader(f"24-hour climate outlook · {ward}", anchor=False)
        view_24 = h_df.head(24) if not h_df.empty else h_df
        if not view_24.empty:
            st.echarts_chart(
                {
                    "tooltip": {"trigger": "axis"},
                    "legend": {"top": 0, "textStyle": {"color": "#cbd5e1", "fontSize": 10}},
                    "grid": {"left": 38, "right": 38, "top": 32, "bottom": 26},
                    "dataset": {"source": view_24[["TimeLabel", "Temperature (°C)", "Humidity (%)", "Rainfall (mm)"]]},
                    "xAxis": {"type": "category", "axisLabel": {"color": "#94a3b8", "fontSize": 10}},
                    "yAxis": [
                        {"type": "value", "name": "°C / mm", "axisLabel": {"color": "#94a3b8", "fontSize": 10}},
                        {"type": "value", "name": "RH %", "min": 0, "max": 100, "axisLabel": {"color": "#94a3b8", "fontSize": 10}},
                    ],
                    "series": [
                        {"type": "line", "name": "Temp (°C)", "smooth": True, "showSymbol": False, "encode": {"x": "TimeLabel", "y": "Temperature (°C)"}, "itemStyle": {"color": "#00D4FF"}},
                        {"type": "line", "name": "Humidity (%)", "yAxisIndex": 1, "smooth": True, "showSymbol": False, "lineStyle": {"type": "dashed"}, "encode": {"x": "TimeLabel", "y": "Humidity (%)"}, "itemStyle": {"color": "#14B8A6"}},
                        {"type": "bar", "name": "Rain (mm)", "encode": {"x": "TimeLabel", "y": "Rainfall (mm)"}, "itemStyle": {"color": "#3B82F6"}},
                    ],
                },
                height=335,
                alt="24-hour temperature, humidity, and rainfall outlook",
            )

# ── Public Health & Early Warning Advisory Summary ────────────────────────────
adv_items = []
if heat_score >= 50:
    adv_items.append(f"Heat Advisory ({temp:.1f}°C): Hydrate & avoid midday sun (12–4 PM).")
if aqi_val > 100:
    adv_items.append(f"Air Quality ({aqi_val} {cpcb['category']}): Sensitive groups limit outdoor exertion.")
if flood_score >= 45:
    adv_items.append(f"Drainage Watch ({loc['drainage_risk']}): Avoid low-lying underpasses.")
if vector_score >= 40:
    adv_items.append(f"Vector Control ({vector_score}/100): Eliminate stagnant water containers.")
if not adv_items:
    adv_items.append("All screening indicators within normal range. Continue routine NMC monitoring.")

st.info(" **Public Health Advisory:** " + " · ".join(adv_items) + " *(Screening guidance; check official IMD/CPCB/NMC bulletins.)*", icon=":material/health_and_safety:")

with st.container(horizontal=True, gap="small"):
    st.page_link("app_pages/live_weather.py", label="Live Weather", icon=":material/partly_cloudy_day:", width="stretch")
    st.page_link("app_pages/heat_impact.py", label="Heat Impact", icon=":material/thermostat:", width="stretch")
    st.page_link("app_pages/rainfall_flood.py", label="Rainfall & Flood", icon=":material/water_drop:", width="stretch")
    st.page_link("app_pages/vector_disease.py", label="Vector Risk", icon=":material/coronavirus:", width="stretch")
    st.page_link("app_pages/air_quality.py", label="Air Quality", icon=":material/air:", width="stretch")
    st.page_link("app_pages/climate_risk_map.py", label="Risk Map & Radar", icon=":material/map:", width="stretch")
