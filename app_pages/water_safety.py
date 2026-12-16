from datetime import datetime, timedelta
import json
from pathlib import Path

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
    load_zones_gdf,
)
from water_safety_engine import (
    BIS_DRINKING_LIMITS,
    CPCB_SURFACE_LIMITS,
    OCW_VERIFIED_INFRA,
    check_surface_water_compliance,
    fetch_nmc_water_samples,
    fetch_nmc_wbd_events_and_outbreaks,
    fetch_nmc_wbd_high_risk_areas,
    fetch_nmc_wbd_linelist_agg,
    fetch_openmeteo_flood,
    fetch_osm_water_sanitation,
    load_esr_stp_inventory,
    load_esr_water_quality,
    load_idsp_outbreaks,
)

zone, ward, loc, current_w, _, _, _, _ = load_active_location_feeds()
today_ist = datetime.now(IST).date()

# ── Load Nagpur-Specific Verified Public & NMC Datasets ───────────────────────
ll_df, ll_src = fetch_nmc_wbd_linelist_agg()
ws_monthly_df, ws_zone_df, ws_src = fetch_nmc_water_samples()
hr_areas_df = fetch_nmc_wbd_high_risk_areas()
ev_df, ob_df = fetch_nmc_wbd_events_and_outbreaks()
idsp_all_df, idsp_src = load_idsp_outbreaks()
idsp_nag_df = (
    idsp_all_df[idsp_all_df["district"].astype(str).str.contains("nagpur", case=False, na=False)]
    if not idsp_all_df.empty
    else pd.DataFrame()
)

wq_df, wq_src = load_esr_water_quality()
stp_df = load_esr_stp_inventory()
flood_df, flood_src = fetch_openmeteo_flood(loc["lat"], loc["lon"])
osm_df, osm_src = fetch_osm_water_sanitation()
hist_30d = fetch_openmeteo_history(loc["lat"], loc["lon"], today_ist - timedelta(days=30), today_ist - timedelta(days=1))

rain_7d = round(float(hist_30d.tail(7)["Rainfall (mm)"].sum()), 1) if not hist_30d.empty else None
rain_14d = round(float(hist_30d.tail(14)["Rainfall (mm)"].sum()), 1) if not hist_30d.empty else None
rain_30d = round(float(hist_30d["Rainfall (mm)"].sum()), 1) if not hist_30d.empty else None
latest_discharge = round(float(flood_df["River Discharge (m³/s)"].dropna().iloc[-1]), 2) if (not flood_df.empty and flood_df["River Discharge (m³/s)"].notna().any()) else None

# Nagpur-only KPIs
total_ll_cases = int(ll_df["Cases"].sum()) if not ll_df.empty else None
total_samples = int(ws_monthly_df["Samples Sent"].sum()) if not ws_monthly_df.empty else None
total_not_potable = int(ws_monthly_df["Not Potable"].sum()) if not ws_monthly_df.empty else None
not_potable_pct = round((total_not_potable / total_samples) * 100, 1) if (total_samples and total_not_potable is not None) else None

# ── Compact 1-Row Nagpur KPI Strip (16:9 Single-Screen Fit) ───────────────────
with st.grid(6, min_column_width=130, gap="small"):
    st.metric(
        "Nagpur WBD Cases",
        f"{total_ll_cases:,}" if total_ll_cases is not None else "Data Not Available",
        delta="De-identified NMC Linelist",
        delta_color="orange" if total_ll_cases else "off",
        icon=":material/coronavirus:",
        border=True,
        height="stretch",
    )
    st.metric(
        "Events / Outbreaks",
        f"{len(ev_df)} / {len(ob_df)}",
        delta=f"+{len(idsp_nag_df)} IDSP Nagpur",
        delta_color="red" if len(ob_df) > 0 else "green",
        icon=":material/notifications_active:",
        border=True,
        height="stretch",
    )
    st.metric(
        "Water Lab Samples",
        f"{total_samples:,}" if total_samples is not None else "Data Not Available",
        delta=f"{not_potable_pct}% Not Potable" if not_potable_pct is not None else "No lab data",
        delta_color="red" if (not_potable_pct or 0) > 15 else "green",
        icon=":material/science:",
        border=True,
        height="stretch",
    )
    st.metric(
        "High-Risk Areas",
        f"{len(hr_areas_df)}",
        delta=f"{len(wq_df)} ESR Lake obs",
        delta_color="orange",
        icon=":material/warning:",
        border=True,
        height="stretch",
    )
    st.metric(
        "OCW Network",
        f"{OCW_VERIFIED_INFRA['water_treatment_plants']} WTP · {OCW_VERIFIED_INFRA['reservoirs_esr']} ESR",
        delta=OCW_VERIFIED_INFRA["pipeline_network_km"],
        delta_color="green",
        icon=":material/water:",
        border=True,
        height="stretch",
    )
    st.metric(
        "30D Rain / Discharge",
        f"{rain_30d:.1f} mm" if rain_30d is not None else "Unavailable",
        delta=f"{latest_discharge:.2f} m³/s GloFAS" if latest_discharge is not None else "No flood data",
        delta_color="blue",
        icon=":material/waves:",
        border=True,
        height="stretch",
    )

# ── 16:9 Tabbed Nagpur Intelligence Workspace ─────────────────────────────────
tab_epi, tab_wq, tab_gis, tab_hydro = st.tabs([
    "Nagpur WBD Surveillance",
    "Water Quality (Lab & ESR Ch.6)",
    "Nagpur Water & Disease GIS Map",
    "Hydrology, Infra & Advisories",
])

# ══════════════════════════════════════════════════════════════════════════════
# TAB 1: NAGPUR-ONLY WBD LINELIST (AGGREGATED), EVENTS & OUTBREAKS
# ══════════════════════════════════════════════════════════════════════════════
with tab_epi:
    if ll_df.empty and ev_df.empty and ob_df.empty:
        st.warning("Nagpur water-borne disease data is **Data Not Available**.", icon=":material/cloud_off:")
    else:
        f1, f2, f3 = st.columns([1.1, 1.2, 1.7], gap="small")
        z_opts = ["All Nagpur Zones"] + sorted(ll_df["Zone"].dropna().unique().tolist()) if not ll_df.empty else ["All Nagpur Zones"]
        sel_z = f1.selectbox("NMC Zone", z_opts, index=0, key="ws_nag_zone")
        d_opts = ["All Diagnoses"] + sorted(ll_df["Diagnosis"].dropna().unique().tolist()) if not ll_df.empty else ["All Diagnoses"]
        sel_d = f2.selectbox("Diagnosis", d_opts, index=0, key="ws_nag_diag")
        f3.caption("**Privacy & Provenance:** Linelist data is strictly aggregated by Zone, Month, and Diagnosis (patient names, phone numbers, and street addresses are excluded).")

        v_ll = ll_df.copy()
        if sel_z != "All Nagpur Zones":
            v_ll = v_ll[v_ll["Zone"] == sel_z]
        if sel_d != "All Diagnoses":
            v_ll = v_ll[v_ll["Diagnosis"] == sel_d]

        c1, c2, c3 = st.columns([1, 1, 1.15], gap="small")
        with c1:
            with st.container(border=True, height="stretch"):
                diag_agg = v_ll.groupby("Diagnosis", as_index=False)["Cases"].sum().sort_values("Cases", ascending=False).head(10)
                fig_diag = px.bar(diag_agg, x="Diagnosis", y="Cases", title="Nagpur WBD Cases by Diagnosis", color="Cases", color_continuous_scale="Teal")
                fig_diag.update_layout(height=340, margin=dict(l=8, r=8, t=34, b=45), xaxis_tickangle=-22, coloraxis_showscale=False)
                st.plotly_chart(fig_diag, width="stretch", alt="Nagpur water-borne disease cases by diagnosis")
        with c2:
            with st.container(border=True, height="stretch"):
                z_agg = v_ll.groupby("Zone", as_index=False)["Cases"].sum().sort_values("Cases", ascending=False)
                fig_z = px.bar(z_agg, x="Cases", y="Zone", orientation="h", title="NMC Zone-Wise WBD Burden", color="Cases", color_continuous_scale="Blues")
                fig_z.update_layout(yaxis=dict(autorange="reversed"), height=340, margin=dict(l=8, r=8, t=34, b=10), coloraxis_showscale=False)
                st.plotly_chart(fig_z, width="stretch", alt="Nagpur zone-wise water-borne disease burden")
        with c3:
            with st.container(border=True, height="stretch"):
                m_agg = v_ll.groupby("Month", as_index=False)["Cases"].sum()
                fig_m = px.line(m_agg, x="Month", y="Cases", markers=True, title="Nagpur Monthly WBD Admissions")
                fig_m.update_layout(height=175, margin=dict(l=8, r=8, t=32, b=10))
                st.plotly_chart(fig_m, width="stretch", alt="Nagpur monthly water-borne disease admissions trend")

                combined_ev = pd.concat([ob_df, ev_df], ignore_index=True) if (not ob_df.empty or not ev_df.empty) else pd.DataFrame()
                if not combined_ev.empty:
                    st.dataframe(combined_ev[["Record Type", "Month", "Zone Name", "Disease", "Area"]], hide_index=True, height=160, width="stretch", alt="Nagpur NMC Outbreak and Event ledger")

# ══════════════════════════════════════════════════════════════════════════════
# TAB 2: NAGPUR WATER QUALITY (NMC WATER LAB + ESR CHAPTER 6 LAKES)
# ══════════════════════════════════════════════════════════════════════════════
with tab_wq:
    wq_mode = st.segmented_control(
        "Water Quality Dataset",
        ["NMC Water Lab Potability (2025–2026)", "NMC ESR Ch.6 Lake Quality (2022–2024)"],
        default="NMC Water Lab Potability (2025–2026)",
        label_visibility="collapsed",
    ) or "NMC Water Lab Potability (2025–2026)"

    if wq_mode == "NMC Water Lab Potability (2025–2026)":
        if ws_monthly_df.empty:
            st.warning("NMC Water Lab Potability dataset is **Data Not Available**.")
        else:
            cw1, cw2 = st.columns([1.25, 1], gap="small")
            with cw1:
                with st.container(border=True, height="stretch"):
                    fig_ws = px.bar(
                        ws_monthly_df,
                        x="Month",
                        y=["Potable", "Not Potable"],
                        barmode="stack",
                        title="Nagpur Monthly Water Sample Testing (Potable vs Not Potable)",
                        color_discrete_map={"Potable": "#10B981", "Not Potable": "#EF4444"},
                    )
                    fig_ws.update_layout(height=345, margin=dict(l=8, r=8, t=34, b=30), legend=dict(orientation="h", y=1.12, x=0))
                    st.plotly_chart(fig_ws, width="stretch", alt="Nagpur monthly potable vs not potable water sample counts")
            with cw2:
                with st.container(border=True, height="stretch"):
                    if not ws_zone_df.empty:
                        z_ws = ws_zone_df.groupby(["Zone", "Zone Name"], as_index=False)[["Samples Sent", "Potable", "Not Potable"]].sum()
                        z_ws["Not Potable %"] = (z_ws["Not Potable"] / z_ws["Samples Sent"].replace(0, pd.NA) * 100).round(1)
                        st.subheader("Zone-Wise Lab Summary", anchor=False)
                        st.dataframe(z_ws.sort_values("Not Potable", ascending=False), hide_index=True, height=310, width="stretch", alt="Zone-wise Nagpur water sample potability summary")
    else:
        if wq_df.empty:
            st.warning("NMC ESR Chapter 6 water quality dataset is **Data Not Available**.")
        else:
            w1, w2, w3 = st.columns([1.2, 1.2, 1.6], gap="small")
            param_list = sorted(wq_df["parameter"].unique().tolist())
            sel_param = w1.selectbox("Parameter", param_list, index=param_list.index("DO") if "DO" in param_list else 0)
            yr_opts = ["Both Years (2022–23 & 2023–24)"] + sorted(wq_df["report_year"].unique().tolist())
            sel_yr = w2.selectbox("ESR Report Year", yr_opts, index=0)
            w3.caption("**Standards Separation:** Lake values use **CPCB Class C Surface Water** limits — never used to declare drinking water potability (BIS IS 10500).")

            view_wq = wq_df[wq_df["parameter"] == sel_param].copy()
            if sel_yr != "Both Years (2022–23 & 2023–24)":
                view_wq = view_wq[view_wq["report_year"] == sel_yr]
            view_wq["CPCB Status"] = view_wq["value"].apply(lambda v: check_surface_water_compliance(sel_param, v))

            cw1, cw2 = st.columns([1.35, 1], gap="small")
            with cw1:
                with st.container(border=True, height="stretch"):
                    unit_lbl = view_wq["unit"].iloc[0] if not view_wq.empty else ""
                    fig_wq = px.bar(view_wq, x="location", y="value", color="report_year", barmode="group", title=f"Nagpur Lakes · {sel_param} ({unit_lbl})", hover_data=["sample_code", "page_no", "CPCB Status"])
                    fig_wq.update_layout(height=320, margin=dict(l=8, r=8, t=34, b=45), xaxis_tickangle=-25)
                    st.plotly_chart(fig_wq, width="stretch", alt="Lake-wise historical water quality comparison")
            with cw2:
                with st.container(border=True, height="stretch"):
                    st.dataframe(view_wq[["report_year", "sample_code", "location", "value", "unit", "CPCB Status", "page_no"]], hide_index=True, height=320, width="stretch", alt="NMC ESR Chapter 6 water quality observations")

# ══════════════════════════════════════════════════════════════════════════════
# TAB 3: NAGPUR WATER & DISEASE SURVEILLANCE GIS MAP (nmc_wards_full.geojson)
# ══════════════════════════════════════════════════════════════════════════════
with tab_gis:
    cg_map, cg_ctrl = st.columns([1.55, 1], gap="small")
    with cg_ctrl:
        with st.container(border=True, height="stretch"):
            st.subheader("Nagpur GIS Layers", anchor=False)
            ws_basemap = st.segmented_control(
                "Basemap",
                ["Street (OSM)", "Satellite (Esri)", "Topo (Esri)"],
                default="Street (OSM)",
                label_visibility="collapsed",
                key="ws_map_basemap",
            ) or "Street (OSM)"
            show_wards_full = st.checkbox("NMC 38 Prabhag Boundaries (Full GeoJSON)", value=True)
            show_zones = st.checkbox("NMC 10 Zone Boundaries", value=True)
            show_ob = st.checkbox(f"Nagpur WBD Outbreaks ({len(ob_df)})", value=True)
            show_ev = st.checkbox(f"Nagpur WBD Events ({len(ev_df)})", value=True)
            show_hr = st.checkbox(f"WBD High-Risk Areas ({len(hr_areas_df)})", value=True)
            show_lakes = st.checkbox("NMC Lakes, Rivers & STPs", value=True)
            show_health = st.checkbox("NMC UPHC & UHWC Facilities (149)", value=False)
            show_osm = st.checkbox(f"OSM Water/Sanitation ({len(osm_df)} unverified)", value=False)
            st.caption(f"Sources: NMC Full Ward GeoJSON, NMC Zones-Wards JSON, {osm_src}")

    with cg_map:
        with st.container(border=True, height="stretch"):
            map_cfg_path = Path("data/nmc/nmc_zones_wards_mapping.json")
            if not map_cfg_path.exists():
                map_cfg_path = Path("nmc_zones_wards_mapping.json")
            m_lat, m_lon, m_zoom = 21.1458, 79.0882, 12
            if map_cfg_path.exists():
                with map_cfg_path.open("r", encoding="utf-8") as mf:
                    m_cfg = json.load(mf)
                    m_lat = float(m_cfg.get("mapCenter", {}).get("lat", 21.1458))
                    m_lon = float(m_cfg.get("mapCenter", {}).get("lng", 79.0882))
                    m_zoom = int(round(float(m_cfg.get("defaultZoom", 12))))

            wm = folium.Map(location=[m_lat, m_lon], zoom_start=m_zoom, tiles=None, control_scale=True)
            if ws_basemap == "Satellite (Esri)":
                folium.TileLayer(
                    tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
                    attr="Esri World Imagery",
                    name="Esri Satellite",
                ).add_to(wm)
            elif ws_basemap == "Topo (Esri)":
                folium.TileLayer(
                    tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}",
                    attr="Esri World Topo",
                    name="Esri Topo",
                ).add_to(wm)
            else:
                folium.TileLayer(tiles="OpenStreetMap", name="OpenStreetMap").add_to(wm)
            Fullscreen(position="topleft").add_to(wm)

            # Build Zone-level WBD & Water Lab lookup from Sheet data to enrich 38-Prabhag polygons
            z_case_map: dict[int, int] = {}
            if not ll_df.empty:
                for z_str, cnt in ll_df.groupby("Zone")["Cases"].sum().items():
                    digits = "".join(ch for ch in str(z_str) if ch.isdigit())
                    if digits:
                        z_case_map[int(digits)] = int(cnt)
            z_np_map: dict[int, int] = {}
            if not ws_zone_df.empty:
                for z_str, cnt in ws_zone_df.groupby("Zone")["Not Potable"].sum().items():
                    digits = "".join(ch for ch in str(z_str) if ch.isdigit())
                    if digits:
                        z_np_map[int(digits)] = int(cnt)

            # Load nmc_wards_full.geojson (preferring data/nmc/nmc_wards_full.geojson or root nmc_wards_full.geojson)
            full_geo_path = Path("data/nmc/nmc_wards_full.geojson")
            if not full_geo_path.exists():
                full_geo_path = Path("nmc_wards_full.geojson")
            if show_wards_full and full_geo_path.exists():
                with full_geo_path.open("r", encoding="utf-8") as gf:
                    wards_full_geo = json.load(gf)
                for feat in wards_full_geo.get("features", []):
                    props = feat.setdefault("properties", {})
                    zno = int(props.get("zoneNo", 0) or 0)
                    props["zoneWbdCases"] = z_case_map.get(zno, 0)
                    props["zoneNotPotable"] = z_np_map.get(zno, 0)
                folium.GeoJson(
                    wards_full_geo,
                    name="NMC 38 Prabhags (Full)",
                    style_function=lambda _: {"fillColor": "#06B6D4", "color": "#0284C7", "weight": 1.4, "fillOpacity": 0.14},
                    highlight_function=lambda _: {"weight": 3.0, "color": "#2DD4BF", "fillOpacity": 0.30},
                    tooltip=folium.GeoJsonTooltip(
                        fields=["prabhagName", "zoneFullName", "zoneWbdCases", "zoneNotPotable"],
                        aliases=["Ward:", "Zone:", "Zone WBD Cases:", "Zone Not-Potable Samples:"],
                    ),
                ).add_to(wm)

            if show_zones:
                zg = load_zones_gdf()
                if zg is not None:
                    folium.GeoJson(
                        zg.__geo_interface__,
                        name="NMC 10 Zones",
                        style_function=lambda _: {"fillColor": "transparent", "color": "#FBBF24", "weight": 2.6, "opacity": 0.85},
                        tooltip=folium.GeoJsonTooltip(fields=["zoneFullName"], aliases=["Zone:"]),
                    ).add_to(wm)

            if show_ob and not ob_df.empty:
                fg_ob = folium.FeatureGroup(name=f"Nagpur WBD Outbreaks ({len(ob_df)})", show=True)
                for _, r in ob_df.iterrows():
                    folium.Marker(
                        [float(r["lat"]), float(r["lon"])],
                        icon=folium.Icon(color="red", icon="exclamation-sign", prefix="glyphicon"),
                        popup=f"<b>OUTBREAK: {r['Disease']}</b><br/>Month: {r['Month']}<br/>Zone: {r['Zone Name']} ({r['Zone No']})<br/>Area: {r['Area']}",
                        tooltip=f"Outbreak: {r['Disease']} ({r['Month']})",
                    ).add_to(fg_ob)
                fg_ob.add_to(wm)

            if show_ev and not ev_df.empty:
                fg_ev = folium.FeatureGroup(name=f"Nagpur WBD Events ({len(ev_df)})", show=True)
                for _, r in ev_df.iterrows():
                    folium.CircleMarker(
                        [float(r["lat"]), float(r["lon"])],
                        radius=7, color="#ffffff", weight=1.5, fill=True, fill_color="#F97316", fill_opacity=0.9,
                        popup=f"<b>EVENT: {r['Disease']}</b><br/>Month: {r['Month']}<br/>Zone: {r['Zone Name']} ({r['Zone No']})<br/>Area: {r['Area']}",
                        tooltip=f"Event: {r['Disease']} ({r['Month']})",
                    ).add_to(fg_ev)
                fg_ev.add_to(wm)

            if show_hr and not hr_areas_df.empty:
                fg_hr = folium.FeatureGroup(name=f"WBD High-Risk Areas ({len(hr_areas_df)})", show=True)
                mc_hr = MarkerCluster().add_to(fg_hr)
                for _, r in hr_areas_df.iterrows():
                    folium.CircleMarker(
                        [float(r["lat"]), float(r["lon"])],
                        radius=5, color="#FDE047", weight=1.2, fill=True, fill_color="#A855F7", fill_opacity=0.85,
                        popup=f"<b>High-Risk Area: {r['Area']}</b><br/>Zone: {r['Zone']} ({r['Zone Name']})",
                        tooltip=f"High-Risk: {r['Area']} ({r['Zone']})",
                    ).add_to(mc_hr)
                fg_hr.add_to(wm)

            if show_lakes:
                wb = fetch_sheet_water_bodies()
                for rv in wb.get("rivers", []):
                    folium.PolyLine([rv["start"], rv["end"]], color="#38BDF8", weight=4, tooltip=f"River: {rv['name']}").add_to(wm)
                for lk in wb.get("lakes", []):
                    folium.CircleMarker([lk["lat"], lk["lon"]], radius=7, color="#06B6D4", fill=True, fill_color="#38BDF8", fill_opacity=0.85, tooltip=f"Lake: {lk['name']} (NMC)").add_to(wm)
                if not stp_df.empty:
                    for _, sr in stp_df.dropna(subset=["lat", "lon"]).iterrows():
                        folium.Marker([float(sr["lat"]), float(sr["lon"])], icon=folium.Icon(color="darkblue", icon="tint", prefix="fa"), tooltip=f"STP: {sr['location']} ({sr['installed_mld']} MLD)").add_to(wm)

            if show_health:
                fac_df, _ = fetch_nmc_health_facilities()
                if not fac_df.empty:
                    mc_h = MarkerCluster(name="NMC UPHC/UHWC").add_to(wm)
                    for _, fr in fac_df.iterrows():
                        folium.CircleMarker([float(fr["lat"]), float(fr["lon"])], radius=5, color="#10B981", fill=True, fill_opacity=0.8, tooltip=f"{fr['name']} ({fr['facility_type']})").add_to(mc_h)

            if show_osm and not osm_df.empty:
                mc_o = MarkerCluster(name="OSM Water/Sanitation").add_to(wm)
                for _, orow in osm_df.iterrows():
                    folium.CircleMarker([float(orow["lat"]), float(orow["lon"])], radius=5, color="#F59E0B", fill=True, fill_opacity=0.75, tooltip=f"{orow['name']} [{orow['category']} · Unverified OSM]").add_to(mc_o)

            folium.LayerControl(collapsed=True).add_to(wm)
            st_folium(wm, width=None, use_container_width=True, height=405, returned_objects=[])

# ══════════════════════════════════════════════════════════════════════════════
# TAB 4: HYDROLOGY, OCW INFRASTRUCTURE & SOURCE AUDIT
# ══════════════════════════════════════════════════════════════════════════════
with tab_hydro:
    ch1, ch2 = st.columns([1.3, 1], gap="small")
    with ch1:
        with st.container(border=True, height="stretch"):
            if not flood_df.empty:
                fig_fl = px.area(flood_df, x="DateLabel", y="River Discharge (m³/s)", title="Modelled River Discharge (Open-Meteo GloFAS Flood API)")
                fig_fl.update_layout(height=205, margin=dict(l=8, r=8, t=34, b=8))
                st.plotly_chart(fig_fl, width="stretch", alt="Modelled river discharge time series")
            if not hist_30d.empty:
                fig_r30 = px.bar(hist_30d, x="DateLabel", y="Rainfall (mm)", title="Nagpur Previous 30-Day Observed Rainfall (Open-Meteo Archive)")
                fig_r30.update_layout(height=180, margin=dict(l=8, r=8, t=34, b=8))
                st.plotly_chart(fig_r30, width="stretch", alt="30-day historical rainfall bar chart")
    with ch2:
        with st.container(border=True, height="stretch"):
            st.subheader("OCW Infrastructure & Source Audit", anchor=False)
            st.info(
                f"**{OCW_VERIFIED_INFRA['operator']}:** {OCW_VERIFIED_INFRA['water_treatment_plants']} WTPs "
                f"({OCW_VERIFIED_INFRA['key_wtps']}), {OCW_VERIFIED_INFRA['reservoirs_esr']} Reservoirs, "
                f"{OCW_VERIFIED_INFRA['pipeline_network_km']} Pipeline · Helpline `{OCW_VERIFIED_INFRA['helpline']}`",
                icon=":material/water:",
            )
            audit_rows = [
                {"Dataset": "Nagpur WBD Linelist (Aggregated)", "Status": ll_src, "Records": f"{len(ll_df)} groups ({total_ll_cases or 0} cases)"},
                {"Dataset": "Nagpur Water Lab Potability", "Status": ws_src, "Records": f"{len(ws_monthly_df)} mo / {len(ws_zone_df)} zone-mo"},
                {"Dataset": "Nagpur WBD Events & Outbreaks", "Status": "NMC WBD Sheet", "Records": f"{len(ev_df)} events / {len(ob_df)} outbreaks"},
                {"Dataset": "Nagpur WBD High-Risk Areas", "Status": "NMC WBD Sheet", "Records": f"{len(hr_areas_df)} Geo-tagged areas"},
                {"Dataset": "IDSP Weekly Reports (Nagpur)", "Status": idsp_src, "Records": f"{len(idsp_nag_df)} Nagpur events"},
                {"Dataset": "NMC ESR Water Quality (Ch.6)", "Status": wq_src, "Records": f"{len(wq_df)} lake obs"},
                {"Dataset": "Open-Meteo Flood & Archive", "Status": flood_src, "Records": f"{len(flood_df)} days"},
            ]
            st.dataframe(pd.DataFrame(audit_rows), hide_index=True, height=235, width="stretch", alt="Nagpur water safety data source audit")
