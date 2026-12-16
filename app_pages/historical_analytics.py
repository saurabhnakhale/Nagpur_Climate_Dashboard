from datetime import date, datetime, timedelta
import pandas as pd
import plotly.express as px
import streamlit as st

from climate_core import (
    IST,
    NAGPUR_CLIMATE_NORMALS,
    fetch_openmeteo_history,
    get_active_location,
)

zone, ward, loc = get_active_location()
today_ist = datetime.now(IST).date()

# ── Filters: Year, Season, Month ──────────────────────────────────────────────
c_yr, c_sn, c_mo = st.columns([1, 1.2, 1.2], gap="small")
with c_yr:
    year_choice = st.selectbox("Year", [today_ist.year, today_ist.year - 1, today_ist.year - 2], index=0)
with c_sn:
    season_choice = st.selectbox("Season", ["All Seasons", "Winter (Dec–Feb)", "Summer (Mar–May)", "Monsoon (Jun–Sep)", "Post-Monsoon (Oct–Nov)"])
with c_mo:
    month_names = ["All Months", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    month_choice = st.selectbox("Month", month_names, index=0)

start_dt = date(year_choice, 1, 1)
end_dt = min(date(year_choice, 12, 31), today_ist - timedelta(days=1))
if start_dt > end_dt:
    start_dt = today_ist - timedelta(days=365)

hist_df = fetch_openmeteo_history(loc["lat"], loc["lon"], start_dt, end_dt)

if hist_df.empty:
    st.warning("Historical archive data temporarily unavailable from Open-Meteo Archive API.", icon=":material/cloud_off:")
    st.stop()

hist_df["MonthNum"] = hist_df["Date"].dt.month
hist_df["MonthName"] = hist_df["Date"].dt.strftime("%b")

def _season_map(m: int) -> str:
    if m in (12, 1, 2):
        return "Winter (Dec–Feb)"
    if m in (3, 4, 5):
        return "Summer (Mar–May)"
    if m in (6, 7, 8, 9):
        return "Monsoon (Jun–Sep)"
    return "Post-Monsoon (Oct–Nov)"

hist_df["Season"] = hist_df["MonthNum"].apply(_season_map)

filtered = hist_df.copy()
if season_choice != "All Seasons":
    filtered = filtered[filtered["Season"] == season_choice]
if month_choice != "All Months":
    m_idx = month_names.index(month_choice)
    filtered = filtered[filtered["MonthNum"] == m_idx]

if filtered.empty:
    st.info("No historical records match the selected Month/Season filter yet for this year.")
    st.stop()

with st.grid(5, min_column_width=140, gap="small"):
    st.metric("Mean Temp", f"{filtered['Mean Temp (°C)'].mean():.1f} °C", delta=f"Dev {filtered['Deviation (°C)'].mean():+.1f} °C", icon=":material/thermostat:", border=True, height="stretch")
    st.metric("Peak Max Temp", f"{filtered['Max Temp (°C)'].max():.1f} °C", delta=f"Min {filtered['Min Temp (°C)'].min():.1f} °C", delta_color="red", icon=":material/local_fire_department:", border=True, height="stretch")
    st.metric("Total Rainfall", f"{filtered['Rainfall (mm)'].sum():.1f} mm", delta=f"Max day {filtered['Rainfall (mm)'].max():.1f} mm", delta_color="blue", icon=":material/water_drop:", border=True, height="stretch")
    st.metric("Hot Days (>=40°C)", f"{int((filtered['Max Temp (°C)'] >= 40).sum())}", delta=f"of {len(filtered)} days", delta_color="orange", icon=":material/wb_sunny:", border=True, height="stretch")
    st.metric("Rainy Days (>=2.5mm)", f"{int((filtered['Rainfall (mm)'] >= 2.5).sum())}", delta=f"Scope: {ward[:14]}", delta_color="green", icon=":material/rainy:", border=True, height="stretch")

c_trend, c_cal = st.columns([1.3, 1], gap="small")

with c_trend:
    with st.container(border=True, height="stretch"):
        st.subheader(f"Historical Temp & Rainfall ({year_choice} · {ward})", anchor=False)
        fig_t = px.line(
            filtered,
            x="Date",
            y=["Max Temp (°C)", "Mean Temp (°C)", "Normal Mean (°C)"],
            title="Observed Daily Temperatures vs 30-Year IMD Normal",
        )
        fig_t.update_layout(height=360, margin=dict(l=10, r=10, t=36, b=10), legend=dict(orientation="h", y=1.12, x=0))
        st.plotly_chart(fig_t, width="stretch", alt="Historical temperature vs 30-year IMD normal")

with c_cal:
    with st.container(border=True, height="stretch"):
        st.subheader("Seasonal Climate Risk Calendar", anchor=False)
        cal_df = (
            hist_df.groupby(["MonthNum", "MonthName"], as_index=False)
            .agg(
                Avg_Max_C=("Max Temp (°C)", "mean"),
                Rain_mm=("Rainfall (mm)", "sum"),
                Hot_Days=("Max Temp (°C)", lambda s: int((s >= 40).sum())),
                Heavy_Rain_Days=("Rainfall (mm)", lambda s: int((s >= 15).sum())),
            )
            .sort_values("MonthNum")
            .round(1)
        )
        heat_mat = cal_df.set_index("MonthName")[["Avg_Max_C", "Hot_Days", "Heavy_Rain_Days"]].T
        fig_cal = px.imshow(
            heat_mat,
            text_auto=True,
            aspect="auto",
            color_continuous_scale="YlOrRd",
            title="Validated Monthly Hazard Calendar (Open-Meteo Archive)",
        )
        fig_cal.update_layout(height=360, margin=dict(l=10, r=10, t=36, b=10))
        st.plotly_chart(fig_cal, width="stretch", alt="Seasonal climate risk calendar heatmap")
