from datetime import datetime, timedelta
import folium
from folium.plugins import Fullscreen, MarkerCluster
import pandas as pd
import plotly.express as px
import streamlit as st
from streamlit_folium import st_folium

from climate_core import (
    IST,
    fetch_openmeteo_history,
    load_active_location_feeds,
)
from gis_engine import (
    fetch_nmc_health_facilities,
    fetch_sheet_water_bodies,
    load_wards_gdf,
)
from water_safety_engine import (
    BIS_DRINKING_LIMITS,
    CPCB_SURFACE_LIMITS,
    OCW_VERIFIED_INFRA,
    check_surface_water_compliance,
    fetch_openmeteo_flood,
    fetch_osm_water_sanitation,
    load_esr_stp_inventory,
    load_esr_water_quality,
    load_idsp_outbreaks,
)

zone, ward, loc, current_w, _, _, _, _ = load_active_location_feeds()
today_ist = datetime.now(IST).date()

# ── Load Verified Public Datasets ─────────────────────────────────────────────
idsp_df, idsp_src = load_idsp_outbreaks()
wq_df, wq_src = load_esr_water_quality()
stp_df = load_esr_stp_inventory()
flood_df, flood_src = fetch_openmeteo_flood(loc["lat"], loc["lon"])
osm_df, osm_src = fetch_osm_water_sanitation()
hist_30d = fetch_openmeteo_history(loc["lat"], loc["lon"], today_ist - timedelta(days=30), today_ist - timedelta(days=1))

rain_7d = round(float(hist_30d.tail(7)["Rainfall (mm)"].sum()), 1) if not hist_30d.empty else None
rain_14d = round(float(hist_30d.tail(14)["Rainfall (mm)"].sum()), 1) if not hist_30d.empty else None
rain_30d = round(float(hist_30d["Rainfall (mm)"].sum()), 1) if not hist_30d.empty else None
latest_discharge = round(float(flood_df["River Discharge (m³/s)"].dropna().iloc[-1]), 2) if (not flood_df.empty and flood_df["River Discharge (m³/s)"].notna().any()) else None

# Outbreak KPIs (strictly outbreak-associated historical counts, never total incidence)
mh_cases = int(idsp_df["outbreak_cases"].sum()) if (not idsp_df.empty and "outbreak_cases" in idsp_df.columns) else None
mh_events = len(idsp_df) if not idsp_df.empty else 0
nag_df = idsp_df[idsp_df["district"].astype(str).str.contains("nagpur", case=False, na=False)] if not idsp_df.empty else pd.DataFrame()
nag_cases = int(nag_df["outbreak_cases"].sum()) if not nag_df.empty else None

# ── Compact 1-Row KPI Strip (16:9 Single-Screen Fit) ──────────────────────────
with st.grid(6, min_column_width=130, gap="small"):
    st.metric(
        "IDSP Outbreaks (MH)",
        f"{mh_cases:,}" if mh_cases is not None else "Data Not Available",
        delta=f"{mh_events} historical events" if mh_events else "No records",
        delta_color="orange" if mh_events else "off",
        icon=":material/coronavirus:",
        border=True,
        height="stretch",
    )
    st.metric(
        "Nagpur Outbreak Cases",
        f"{nag_cases:,}" if nag_cases is not None else "Data Not Available",
        delta=f"{len(nag_df)} IDSP events" if not nag_df.empty else "No Nagpur events",
        delta_color="red" if (nag_cases or 0) > 0 else "off",
        icon=":material/location_city:",
        border=True,
        height="stretch",
    )
    st.metric(
        "ESR Lake Samples",
        f"{len(wq_df)}" if not wq_df.empty else "Data Not Available",
        delta="2022–23 & 2023–24",
        delta_color="blue",
        icon=":material/science:",
        border=True,
        height="stretch",
    )
    st.metric(
        "OCW Water Network",
        f"{OCW_VERIFIED_INFRA['water_treatment_plants']} WTP · {OCW_VERIFIED_INFRA['reservoirs_esr']} ESR",
        delta=OCW_VERIFIED_INFRA["pipeline_network_km"],
        delta_color="green",
        icon=":material/water:",
        border=True,
        height="stretch",
    )
    st.metric(
        "Rain (7d / 14d / 30d)",
        f"{rain_7d:.1f} / {rain_30d:.1f} mm" if rain_7d is not None else "Unavailable",
        delta=f"14d: {rain_14d:.1f} mm" if rain_14d is not None else "Archive offline",
        delta_color="blue",
        icon=":material/rainy:",
        border=True,
        height="stretch",
    )
    st.metric(
        "River Discharge (Model)",
        f"{latest_discharge:.2f} m³/s" if latest_discharge is not None else "Unavailable",
        delta="GloFAS Flood API",
        delta_color="blue",
        icon=":material/waves:",
        border=True,
        height="stretch",
    )

# ── 16:9 Tabbed Intelligence Workspace ────────────────────────────────────────
tab_idsp, tab_wq, tab_gis, tab_hydro = st.tabs([
    "IDSP Outbreak Surveillance",
    "Water Quality (NMC ESR Ch.6)",
    "Water & Sanitation GIS Map",
    "Hydrology, Infra & Advisories",
])

# ══════════════════════════════════════════════════════════════════════════════
# TAB 1: IDSP WEEKLY OUTBREAK REPORTS (HISTORICAL, DEDUPLICATED)
# ══════════════════════════════════════════════════════════════════════════════
with tab_idsp:
    if idsp_df.empty:
        st.warning("IDSP weekly outbreak dataset is **Data Not Available**. Run the IDSP extractor or verify network connectivity.", icon=":material/cloud_off:")
    else:
        f1, f2, f3 = st.columns([1.2, 1.2, 1.6], gap="small")
        dist_opts = ["All Maharashtra Districts", "Nagpur Only"] + sorted(idsp_df["district"].dropna().astype(str).unique().tolist())
        sel_dist = f1.selectbox("District Scope", dist_opts, index=0, key="ws_dist_filter")
        dis_opts = ["All Water-Borne Diseases"] + sorted(idsp_df["disease"].dropna().astype(str).unique().tolist())
        sel_dis = f2.selectbox("Disease", dis_opts, index=0, key="ws_dis_filter")
        f3.caption("**Note:** Counts represent **historical IDSP outbreak-associated cases** (not total citywide disease incidence).")

        view_idsp = idsp_df.copy()
        if sel_dist == "Nagpur Only":
            view_idsp = view_idsp[view_idsp["district"].astype(str).str.contains("nagpur", case=False, na=False)]
        elif sel_dist != "All Maharashtra Districts":
            view_idsp = view_idsp[view_idsp["district"].astype(str) == sel_dist]
        if sel_dis != "All Water-Borne Diseases":
            view_idsp = view_idsp[view_idsp["disease"].astype(str) == sel_dis]

        c_d1, c_d2, c_d3 = st.columns([1, 1, 1.15], gap="small")
        with c_d1:
            with st.container(border=True, height="stretch"):
                dis_agg = view_idsp.groupby("disease", as_index=False)["outbreak_cases"].sum().sort_values("outbreak_cases", ascending=False)
                fig_d = px.bar(dis_agg, x="disease", y="outbreak_cases", title="Outbreak-Associated Cases by Disease", color="outbreak_cases", color_continuous_scale="Teal")
                fig_d.update_layout(height=340, margin=dict(l=8, r=8, t=34, b=40), xaxis_tickangle=-20, coloraxis_showscale=False)
                st.plotly_chart(fig_d, width="stretch", alt="Disease-wise IDSP outbreak case distribution")
        with c_d2:
            with st.container(border=True, height="stretch"):
                dist_agg = view_idsp.groupby("district", as_index=False)["outbreak_cases"].sum().sort_values("outbreak_cases", ascending=False).head(12)
                fig_mh = px.bar(dist_agg, x="outbreak_cases", y="district", orientation="h", title="Maharashtra District Comparison (Top 12)", color="outbreak_cases", color_continuous_scale="Blues")
                fig_mh.update_layout(yaxis=dict(autorange="reversed"), height=340, margin=dict(l=8, r=8, t=34, b=10), coloraxis_showscale=False)
                st.plotly_chart(fig_mh, width="stretch", alt="Maharashtra district-wise outbreak comparison")
        with c_d3:
            with st.container(border=True, height="stretch"):
                if "week" in view_idsp.columns and view_idsp["week"].notna().any():
                    wk_agg = view_idsp.groupby(["year", "week"], as_index=False)["outbreak_cases"].sum().sort_values(["year", "week"])
                    wk_agg["Period"] = wk_agg["year"].astype(int).astype(str) + "-W" + wk_agg["week"].astype(int).astype(str).str.zfill(2)
                    fig_wk = px.line(wk_agg, x="Period", y="outbreak_cases", markers=True, title="Weekly Outbreak Trend (IDSP)")
                    fig_wk.update_layout(height=180, margin=dict(l=8, r=8, t=32, b=10))
                    st.plotly_chart(fig_wk, width="stretch", alt="Weekly IDSP outbreak trend")
                st.dataframe(view_idsp[["outbreak_id", "district", "disease", "outbreak_cases", "deaths", "reporting_date", "status"]], hide_index=True, height=155, width="stretch", alt="Deduplicated IDSP outbreak records")

# ══════════════════════════════════════════════════════════════════════════════
# TAB 2: NMC ESR CHAPTER 6 WATER QUALITY (HISTORICAL 2022–23 vs 2023–24)
# ══════════════════════════════════════════════════════════════════════════════
with tab_wq:
    if wq_df.empty:
        st.warning("NMC ESR Chapter 6 water quality dataset is **Data Not Available**.", icon=":material/science:")
    else:
        w1, w2, w3 = st.columns([1.2, 1.2, 1.6], gap="small")
        param_list = sorted(wq_df["parameter"].unique().tolist())
        sel_param = w1.selectbox("Water Quality Parameter", param_list, index=param_list.index("DO") if "DO" in param_list else 0)
        yr_opts = ["Both Years (2022–23 & 2023–24)"] + sorted(wq_df["report_year"].unique().tolist())
        sel_yr = w2.selectbox("ESR Report Year", yr_opts, index=0)
        w3.caption("**Standards Separation:** Lake values are evaluated against **CPCB Class C Surface Water** limits — never used to declare drinking water safety (BIS IS 10500).")

        view_wq = wq_df[wq_df["parameter"] == sel_param].copy()
        if sel_yr != "Both Years (2022–23 & 2023–24)":
            view_wq = view_wq[view_wq["report_year"] == sel_yr]
        view_wq["CPCB Status"] = view_wq["value"].apply(lambda v: check_surface_water_compliance(sel_param, v))

        cw1, cw2 = st.columns([1.35, 1], gap="small")
        with cw1:
            with st.container(border=True, height="stretch"):
                unit_lbl = view_wq["unit"].iloc[0] if not view_wq.empty else ""
                fig_wq = px.bar(
                    view_wq,
                    x="location",
                    y="value",
                    color="report_year",
                    barmode="group",
                    title=f"Nagpur Lakes · {sel_param} ({unit_lbl}) — Historical ESR Comparison",
                    hover_data=["sample_code", "page_no", "CPCB Status"],
                )
                fig_wq.update_layout(height=360, margin=dict(l=8, r=8, t=34, b=48), xaxis_tickangle=-25)
                st.plotly_chart(fig_wq, width="stretch", alt="Lake-wise historical water quality comparison")
        with cw2:
            with st.container(border=True, height="stretch"):
                st.subheader("Extracted ESR Table + Standards", anchor=False)
                st.dataframe(view_wq[["report_year", "sample_code", "location", "value", "unit", "CPCB Status", "page_no"]], hide_index=True, height=230, width="stretch", alt="NMC ESR Chapter 6 water quality observations")
                std_rows = [{"Standard": "CPCB Surface (Class C)", "Parameter": k, "Min": v[0], "Max": v[1], "Unit": v[2]} for k, v in CPCB_SURFACE_LIMITS.items()]
                std_rows += [{"Standard": "BIS IS 10500 Drinking", "Parameter": k, "Min": v[0], "Max": v[1], "Unit": v[2]} for k, v in BIS_DRINKING_LIMITS.items()]
                st.dataframe(pd.DataFrame(std_rows), hide_index=True, height=120, width="stretch", alt="CPCB surface vs BIS drinking water standards")

# ══════════════════════════════════════════════════════════════════════════════
# TAB 3: WATER & SANITATION INTERACTIVE GIS MAP
# ══════════════════════════════════════════════════════════════════════════════
with tab_gis:
    cg_map, cg_ctrl = st.columns([1.55, 1], gap="small")
    with cg_ctrl:
        with st.container(border=True, height="stretch"):
            st.subheader("GIS Layers & Infrastructure", anchor=False)
            show_lakes = st.checkbox("NMC Lakes & Rivers (Verified Sheet)", value=True)
            show_stp = st.checkbox("NMC Sewage Treatment Plants (ESR)", value=True)
            show_health = st.checkbox("NMC UPHC & UHWC Facilities (149)", value=True)
            show_osm = st.checkbox(f"OSM Water/Sanitation ({len(osm_df)} unverified)", value=True)
            st.divider()
            st.markdown(f"**{OCW_VERIFIED_INFRA['operator']}**")
            st.caption(
                f"- WTPs: **{OCW_VERIFIED_INFRA['water_treatment_plants']}** ({OCW_VERIFIED_INFRA['key_wtps']})\n"
                f"- Reservoirs (ESRs): **{OCW_VERIFIED_INFRA['reservoirs_esr']}**\n"
                f"- Pipeline Network: **{OCW_VERIFIED_INFRA['pipeline_network_km']}** · Helpline: `{OCW_VERIFIED_INFRA['helpline']}`"
            )
            st.caption(f"Attribution: {osm_src} · Unverified community features are explicitly labeled.")

    with cg_map:
        with st.container(border=True, height="stretch"):
            wm = folium.Map(location=[21.1458, 79.0882], zoom_start=12, tiles="CartoDB dark_matter", control_scale=True)
            Fullscreen(position="topleft").add_to(wm)
            wards_gdf = load_wards_gdf()
            if wards_gdf is not None:
                folium.GeoJson(
                    wards_gdf.__geo_interface__,
                    style_function=lambda _: {"fillColor": "transparent", "color": "#06B6D4", "weight": 1.1, "opacity": 0.55},
                    tooltip=folium.GeoJsonTooltip(fields=["prabhagName", "zoneFullName"], aliases=["Ward:", "Zone:"]),
                ).add_to(wm)
            if show_lakes:
                wb = fetch_sheet_water_bodies()
                for rv in wb.get("rivers", []):
                    folium.PolyLine([rv["start"], rv["end"]], color="#38BDF8", weight=4, tooltip=f"River: {rv['name']}").add_to(wm)
                for lk in wb.get("lakes", []):
                    folium.CircleMarker([lk["lat"], lk["lon"]], radius=7, color="#06B6D4", fill=True, fill_color="#38BDF8", fill_opacity=0.85, tooltip=f"Lake: {lk['name']} (Verified NMC)").add_to(wm)
            if show_stp and not stp_df.empty:
                for _, sr in stp_df.dropna(subset=["lat", "lon"]).iterrows():
                    folium.Marker(
                        [float(sr["lat"]), float(sr["lon"])],
                        icon=folium.Icon(color="darkblue", icon="tint", prefix="fa"),
                        tooltip=f"STP: {sr['location']} ({sr['installed_mld']} MLD · {sr['technology']})",
                    ).add_to(wm)
            if show_health:
                fac_df, _ = fetch_nmc_health_facilities()
                if not fac_df.empty:
                    mc = MarkerCluster(name="NMC UPHC/UHWC").add_to(wm)
                    for _, fr in fac_df.iterrows():
                        folium.CircleMarker([float(fr["lat"]), float(fr["lon"])], radius=5, color="#10B981", fill=True, fill_opacity=0.8, tooltip=f"{fr['name']} ({fr['facility_type']})").add_to(mc)
            if show_osm and not osm_df.empty:
                mc_osm = MarkerCluster(name="OSM Water/Sanitation").add_to(wm)
                for _, orow in osm_df.iterrows():
                    folium.CircleMarker([float(orow["lat"]), float(orow["lon"])], radius=5, color="#F59E0B", fill=True, fill_opacity=0.75, tooltip=f"{orow['name']} [{orow['category']} · Unverified OSM]").add_to(mc_osm)
            folium.LayerControl(collapsed=True).add_to(wm)
            st_folium(wm, width=None, use_container_width=True, height=400, returned_objects=[])

# ══════════════════════════════════════════════════════════════════════════════
# TAB 4: HYDROLOGY, RAINFALL ASSOCIATION & PUBLIC HEALTH ADVISORIES
# ══════════════════════════════════════════════════════════════════════════════
with tab_hydro:
    ch1, ch2 = st.columns([1.3, 1], gap="small")
    with ch1:
        with st.container(border=True, height="stretch"):
            if not flood_df.empty:
                fig_fl = px.area(flood_df, x="DateLabel", y="River Discharge (m³/s)", title="Modelled River Discharge (Open-Meteo GloFAS Flood API · 30d Past + 7d)")
                fig_fl.update_layout(height=210, margin=dict(l=8, r=8, t=34, b=8))
                st.plotly_chart(fig_fl, width="stretch", alt="Modelled river discharge time series")
            else:
                st.info("Open-Meteo Flood API river discharge unavailable.")
            if not hist_30d.empty:
                fig_r30 = px.bar(hist_30d, x="DateLabel", y="Rainfall (mm)", title="Nagpur Previous 30-Day Observed Rainfall (Open-Meteo Archive)")
                fig_r30.update_layout(height=180, margin=dict(l=8, r=8, t=34, b=8))
                st.plotly_chart(fig_r30, width="stretch", alt="30-day historical rainfall bar chart")
    with ch2:
        with st.container(border=True, height="stretch"):
            st.subheader("Public Health Advisories & Source Audit", anchor=False)
            st.info(
                "**Water-Borne Disease Prevention:** Boil or chlorinate drinking water after heavy rain/waterlogging; "
                "report acute diarrhoea, cholera, typhoid, or jaundice clusters to **NMC Health / IDSP**. "
                "*(Weather & lake metrics alone never confirm drinking water potability.)*",
                icon=":material/health_and_safety:",
            )
            audit_rows = [
                {"Dataset": "IDSP Weekly Outbreaks", "Status": idsp_src, "Records": len(idsp_df)},
                {"Dataset": "NMC ESR Water Quality (Ch.6)", "Status": wq_src, "Records": len(wq_df)},
                {"Dataset": "NMC STP Inventory (Table 6.3)", "Status": "ESR 2022–24", "Records": len(stp_df)},
                {"Dataset": "OCW Water Infrastructure", "Status": "Official OCW", "Records": 5},
                {"Dataset": "Open-Meteo Flood API", "Status": flood_src, "Records": len(flood_df)},
                {"Dataset": "OSM Water & Sanitation", "Status": osm_src, "Records": len(osm_df)},
            ]
            st.dataframe(pd.DataFrame(audit_rows), hide_index=True, height=205, width="stretch", alt="Water safety data source audit")
