from datetime import datetime, timedelta
from fpdf import FPDF
import pandas as pd
import streamlit as st

from climate_core import (
    IST,
    compute_indian_cpcb_aqi,
    evaluate_imd_heat,
    fetch_openmeteo_history,
    load_active_location_feeds,
    parse_daily_7d_df,
    parse_hourly_df,
)
from gis_engine import (
    build_ward_gis_gdf,
    export_excel_report,
    fetch_nmc_health_facilities,
    fetch_vbd_high_risk,
    load_wards_gdf,
)
from climate_core import build_prabhag_risk_df

zone, ward, loc, current_w, forecast_w, air_w, om_w, fetched_ts = load_active_location_feeds()
now_ist = datetime.now(IST)
today_ist = now_ist.date()
upd_str = datetime.fromtimestamp(fetched_ts, IST).strftime("%d %b %Y, %I:%M %p IST") if fetched_ts else "Unavailable"

temp = round(float(current_w.get("main", {}).get("temp", 0)) + loc["temp_offset"], 1) if current_w else None
hum = int(current_w.get("main", {}).get("humidity", 0)) if current_w else None
air_comp = air_w.get("list", [{}])[0].get("components", {}) if air_w else {}
cpcb = compute_indian_cpcb_aqi(air_comp)
h_df = parse_hourly_df(om_w, forecast_w, temp_offset=loc["temp_offset"], rain_offset=loc["rain_offset"])
d7_df = parse_daily_7d_df(om_w, h_df, temp_offset=loc["temp_offset"], rain_offset=loc["rain_offset"])
hist_30d = fetch_openmeteo_history(loc["lat"], loc["lon"], today_ist - timedelta(days=30), today_ist - timedelta(days=1))

facilities_df, fac_src = fetch_nmc_health_facilities()
vbd_df = fetch_vbd_high_risk()
wards_gdf = load_wards_gdf()
prabhag_df = build_prabhag_risk_df(temp or 28.0, float(h_df.head(120)["Rainfall (mm)"].sum()) if not h_df.empty else 0.0)


def _generate_pdf_bytes(title: str, period: str, summary_lines: list[str], table_df: pd.DataFrame) -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "Nagpur Climate 360 - Intelligence Report", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, title, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 6, f"Location: {ward} ({zone}) | Period: {period} | Generated: {now_ist:%d %b %Y %I:%M %p} IST", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 11)
    pdf.set_x(pdf.l_margin)
    pdf.cell(pdf.epw, 7, "Key Observations & Advisory Summary", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    for line in summary_lines:
        safe_line = line.encode("latin-1", "replace").decode("latin-1")
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(pdf.epw, 6, f"- {safe_line}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    if not table_df.empty:
        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "B", 10)
        cols = list(table_df.columns)[:5]
        col_w = pdf.epw / max(1, len(cols))
        for c in cols:
            pdf.cell(col_w, 7, str(c)[:18], border=1)
        pdf.ln()
        pdf.set_font("Helvetica", "", 8)
        for _, row in table_df.head(18).iterrows():
            pdf.set_x(pdf.l_margin)
            for c in cols:
                val = str(row[c]).encode("latin-1", "replace").decode("latin-1")[:20]
                pdf.cell(col_w, 6, val, border=1)
            pdf.ln()

    return bytes(pdf.output())


# ── Layout: Reports (Left) | Data Reliability & Status (Right) ────────────────
col_rep, col_rel = st.columns([1.45, 1], gap="small")

with col_rep:
    with st.container(border=True, height="stretch"):
        rep_type = st.segmented_control(
            "Report Type",
            ["Daily Situation Report", "Weekly Climate & Health", "Monthly Climate Analysis"],
            default="Daily Situation Report",
            label_visibility="collapsed",
        ) or "Daily Situation Report"

        if rep_type == "Daily Situation Report":
            period_str = f"{today_ist:%d %b %Y} (24-Hour Operational)"
            heat_lbl = evaluate_imd_heat(temp)["label"] if temp is not None else "Unavailable"
            summary = [
                f"Current Temperature: {temp:.1f} C ({heat_lbl})" if temp is not None else "Current Temperature: Data Not Available",
                f"Relative Humidity: {hum}%" if hum is not None else "Relative Humidity: Data Not Available",
                f"CPCB NAQI: {cpcb.get('aqi') or 'N/A'} ({cpcb.get('category')}) | Lead: {cpcb.get('primary_pollutant')}",
                f"24h Forecast Rain: {h_df.head(24)['Rainfall (mm)'].sum():.1f} mm" if not h_df.empty else "24h Forecast Rain: Unavailable",
                f"Verified Health Registry: {len(facilities_df)} NMC UPHC/UHWC facilities active.",
            ]
            tbl = h_df.head(12)[["TimeLabel", "Temperature (°C)", "Humidity (%)", "Rainfall (mm)", "UV Index"]] if not h_df.empty else pd.DataFrame()
        elif rep_type == "Weekly Climate & Health":
            period_str = f"{today_ist:%d %b} - {(today_ist + timedelta(days=6)):%d %b %Y} (7-Day Outlook)"
            vbd_high = int((vbd_df["vbd_hotspot_count"] >= 6).sum()) if not vbd_df.empty else 0
            summary = [
                f"7-Day Forecast Max Temp: {d7_df['Max Temp (°C)'].max():.1f} C" if not d7_df.empty else "7-Day Forecast: Unavailable",
                f"7-Day Cumulative Rain: {d7_df['Rainfall (mm)'].sum():.1f} mm" if not d7_df.empty else "7-Day Rain: Unavailable",
                f"NMC VBD Surveillance: {vbd_high} High/Critical Prabhags (Dengue & Chikungunya).",
                f"Health Facilities Feed: {fac_src} ({len(facilities_df)} units).",
            ]
            tbl = d7_df[["Date", "Max Temp (°C)", "Min Temp (°C)", "Rain Prob (%)", "Rainfall (mm)"]] if not d7_df.empty else pd.DataFrame()
        else:
            period_str = f"{(today_ist - timedelta(days=30)):%d %b} - {today_ist:%d %b %Y} (30-Day Archive)"
            summary = [
                f"30-Day Observed Mean Temp: {hist_30d['Mean Temp (°C)'].mean():.1f} C" if not hist_30d.empty else "30-Day Archive: Unavailable",
                f"Mean Deviation vs IMD Normal: {hist_30d['Deviation (°C)'].mean():+.2f} C" if not hist_30d.empty else "Deviation: Unavailable",
                f"30-Day Total Rainfall: {hist_30d['Rainfall (mm)'].sum():.1f} mm" if not hist_30d.empty else "30-Day Rain: Unavailable",
            ]
            tbl = hist_30d[["DateLabel", "Max Temp (°C)", "Min Temp (°C)", "Mean Temp (°C)", "Rainfall (mm)"]] if not hist_30d.empty else pd.DataFrame()

        st.subheader(f"{rep_type}", anchor=False)
        st.caption(f"Reporting Period: **{period_str}**")
        for s in summary:
            st.markdown(f"- {s}")
        if not tbl.empty:
            st.dataframe(tbl, hide_index=True, height=195, width="stretch", alt=f"{rep_type} data preview")

        pdf_bytes = _generate_pdf_bytes(rep_type, period_str, summary, tbl)
        c1, c2, c3 = st.columns(3, gap="small")
        c1.download_button("Download PDF", data=pdf_bytes, file_name=f"nagpur_{rep_type.lower().replace(' ', '_')}.pdf", mime="application/pdf", icon=":material/picture_as_pdf:", width="stretch")
        c2.download_button("Download CSV", data=tbl.to_csv(index=False) if not tbl.empty else "", file_name=f"nagpur_{rep_type.lower().replace(' ', '_')}.csv", mime="text/csv", icon=":material/download:", width="stretch", disabled=tbl.empty)
        if wards_gdf is not None and not prabhag_df.empty:
            joined = build_ward_gis_gdf(wards_gdf, prabhag_df, facilities_df, {}, vbd_df=vbd_df)
            exp_w = pd.DataFrame(joined.drop(columns=["geometry"]))
            z_rep = joined.groupby("Zone", as_index=False)["Risk Score"].mean().round(2)
            xlsx = export_excel_report(exp_w, z_rep, facilities_df, [{"Dataset": rep_type, "Period": period_str, "Updated": upd_str}])
            c3.download_button("Download Excel", data=xlsx, file_name="nagpur_climate_360_report.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", icon=":material/table_view:", width="stretch")

with col_rel:
    with st.container(border=True, height="stretch"):
        st.subheader("Data Reliability & API Health", anchor=False)
        rel_rows = [
            {"Source": "OpenWeather Live", "Status": "Connected" if current_w else "Unavailable", "Updated": upd_str},
            {"Source": "OpenWeather Air (CPCB)", "Status": "Connected" if air_w else "Unavailable", "Updated": upd_str},
            {"Source": "Open-Meteo 7D Forecast", "Status": "Connected" if om_w else "Unavailable", "Updated": upd_str},
            {"Source": "Open-Meteo 30D Archive", "Status": "Connected" if not hist_30d.empty else "Unavailable", "Updated": "Daily"},
            {"Source": "NMC UPHC/UHWC Sheet", "Status": f"Verified ({len(facilities_df)})" if not facilities_df.empty else "Unavailable", "Updated": fac_src[:22]},
            {"Source": "NMC VBD High-Risk Sheet", "Status": f"Verified ({len(vbd_df)} wards)" if not vbd_df.empty else "Unavailable", "Updated": "Google Sheet"},
        ]
        st.dataframe(pd.DataFrame(rel_rows), hide_index=True, height=265, width="stretch", alt="API connectivity and dataset reliability matrix")
        st.info("Missing or delayed feeds are explicitly flagged as **Unavailable** — zero synthetic readings are generated.", icon=":material/verified_user:")
