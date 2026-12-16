from datetime import datetime, timedelta
import pandas as pd
import streamlit as st

from climate_core import (
    IST,
    compute_indian_cpcb_aqi,
    compute_wbgt,
    evaluate_imd_heat,
    load_active_location_feeds,
    parse_hourly_df,
)
from gis_engine import fetch_vbd_high_risk

zone, ward, loc, current_w, forecast_w, air_w, om_w, fetched_ts = load_active_location_feeds()
now_ist = datetime.now(IST)
issue_str = datetime.fromtimestamp(fetched_ts, IST).strftime("%d %b %Y, %I:%M %p IST") if fetched_ts else now_ist.strftime("%d %b %Y, %I:%M %p IST")
valid_24h = (now_ist + timedelta(hours=24)).strftime("%d %b %Y, %I:%M %p IST")
valid_5d = (now_ist + timedelta(days=5)).strftime("%d %b %Y, %I:%M %p IST")

if not current_w:
    st.error("Live telemetry unavailable — cannot evaluate real-time screening alerts.", icon=":material/cloud_off:")
    st.stop()

main = current_w.get("main", {})
temp = round(float(main.get("temp", 0)) + loc["temp_offset"], 1)
feels = round(float(main.get("feels_like", 0)) + loc["temp_offset"], 1)
hum = int(main.get("humidity", 0))
h_df = parse_hourly_df(om_w, forecast_w, temp_offset=loc["temp_offset"], rain_offset=loc["rain_offset"])
uv_now = float(h_df.iloc[0]["UV Index"]) if not h_df.empty else 3.0
rain_24h = round(float(h_df.head(24)["Rainfall (mm)"].sum()), 1) if not h_df.empty else 0.0
rain_5d = round(float(h_df.head(120)["Rainfall (mm)"].sum()), 1) if not h_df.empty else 0.0
wbgt = compute_wbgt(temp, hum, uv_now)
heat_meta = evaluate_imd_heat(temp)

air_comp = air_w.get("list", [{}])[0].get("components", {}) if air_w else {}
cpcb = compute_indian_cpcb_aqi(air_comp)
aqi_val = cpcb["aqi"] if cpcb["aqi"] is not None else 0

vbd_df = fetch_vbd_high_risk()
vbd_crit_count = int((vbd_df["vbd_hotspot_count"] >= 6).sum()) if not vbd_df.empty else 0

alerts = []
# 1. Thermal / Heatwave Screening
if temp >= 40.0 or wbgt["wbgt"] >= 28.0:
    sev = "Critical" if temp >= 45.0 or wbgt["wbgt"] >= 32.0 else "High"
    alerts.append({
        "Alert": f"Thermal Stress ({heat_meta['label']})",
        "Severity": sev,
        "Classification": "Dashboard Screening Advisory (IMD Threshold Ref.)",
        "Affected Location": f"{ward} ({zone})",
        "Issue Time": issue_str,
        "Validity": valid_24h,
        "Data Source": "OpenWeather + Open-Meteo",
        "Preventive Action": "Avoid outdoor work 12:00–16:00, hydrate frequently, open NMC Cold Wards.",
    })

# 2. Rainfall & Drainage Screening
if rain_24h >= 15.0 or rain_5d >= 35.0:
    sev = "Critical" if rain_24h >= 64.5 else "Moderate"
    alerts.append({
        "Alert": f"Heavy Rain / Waterlogging Watch ({rain_24h:.1f} mm / 24h)",
        "Severity": sev,
        "Classification": "Dashboard Screening Advisory (Forecast)",
        "Affected Location": f"{ward} (Drainage: {loc['drainage_risk']})",
        "Issue Time": issue_str,
        "Validity": valid_5d,
        "Data Source": "Open-Meteo 5-Day Forecast",
        "Preventive Action": "Clear stormwater drains; avoid Nag Nadi / Pili Nadi low-lying underpasses.",
    })

# 3. CPCB Air Quality Screening
if aqi_val > 100:
    sev = "Critical" if aqi_val > 300 else ("High" if aqi_val > 200 else "Moderate")
    alerts.append({
        "Alert": f"Elevated CPCB NAQI ({aqi_val} — {cpcb['category']})",
        "Severity": sev,
        "Classification": "Dashboard Screening Advisory (CPCB Scale)",
        "Affected Location": f"{ward} ({zone})",
        "Issue Time": issue_str,
        "Validity": valid_24h,
        "Data Source": "OpenWeather Air Pollution -> CPCB NAQI",
        "Preventive Action": "Sensitive groups wear N95 masks outdoors; reduce vigorous outdoor exercise.",
    })

# 4. Vector-Borne Disease Surveillance (Verified NMC Sheet)
if vbd_crit_count > 0:
    alerts.append({
        "Alert": f"VBD High-Risk Localities ({vbd_crit_count} Prabhags >= 6 localities)",
        "Severity": "High" if (22 <= temp <= 34 and hum >= 60) else "Moderate",
        "Classification": "Official NMC Surveillance Registry + Climate Screening",
        "Affected Location": "Nagpur High-Risk Prabhags (Dengue & Chikungunya)",
        "Issue Time": issue_str,
        "Validity": "Ongoing Seasonal Surveillance",
        "Data Source": "NMC Health Google Sheet (gid=1337317138)",
        "Preventive Action": "Conduct source reduction, fogging, and larvicide drives in flagged localities.",
    })

if not alerts:
    alerts.append({
        "Alert": "No Active Hazard Thresholds Triggered",
        "Severity": "Normal",
        "Classification": "Dashboard Screening Status",
        "Affected Location": f"{ward} ({zone})",
        "Issue Time": issue_str,
        "Validity": valid_24h,
        "Data Source": "OpenWeather · Open-Meteo · CPCB · NMC",
        "Preventive Action": "Continue routine environmental and public health monitoring.",
    })

with st.grid(4, min_column_width=170, gap="small"):
    st.metric("Active Advisories", f"{sum(1 for a in alerts if a['Severity'] != 'Normal')}", delta=f"Scope: {ward[:14]}", delta_color="red" if any(a["Severity"] == "Critical" for a in alerts) else "orange", icon=":material/notifications_active:", border=True, height="stretch")
    st.metric("Thermal Status", heat_meta["label"].split(" (")[0], delta=f"{temp:.1f}°C · WBGT {wbgt['wbgt']:.1f}°C", delta_color=heat_meta["delta_color"], icon=":material/thermostat:", border=True, height="stretch")
    st.metric("24h Rain / CPCB AQI", f"{rain_24h:.1f} mm", delta=f"AQI {aqi_val} ({cpcb['category']})", delta_color=cpcb["delta_color"], icon=":material/air:", border=True, height="stretch")
    st.metric("VBD Surveillance", f"{vbd_crit_count} high wards", delta="Verified NMC Sheet", delta_color="orange" if vbd_crit_count > 0 else "green", icon=":material/coronavirus:", border=True, height="stretch")

c_left, c_right = st.columns([1.65, 1], gap="small")
with c_left:
    with st.container(border=True, height="stretch"):
        st.subheader("Centralized Early Warning & Screening Alerts", anchor=False)
        st.dataframe(pd.DataFrame(alerts), hide_index=True, height=340, width="stretch", alt="Centralized early warning and public health advisory table")
with c_right:
    with st.container(border=True, height="stretch"):
        st.subheader("Official Bulletins vs Screening", anchor=False)
        st.warning(
            "**Dashboard-Generated Advisories** are automated screening signals derived from live API thresholds. "
            "Always verify **Official Government Warnings** before issuing emergency orders.",
            icon=":material/policy:",
        )
        st.markdown(
            "- **IMD Regional Meteorological Centre Nagpur:** Official heatwave, thunderstorm & heavy rainfall warnings.\n"
            "- **CPCB / MPCB:** Official regulatory 24-hour National Air Quality Index bulletins.\n"
            "- **NMC Health Department:** Official ward-level Dengue, Malaria & Chikungunya control directives."
        )
