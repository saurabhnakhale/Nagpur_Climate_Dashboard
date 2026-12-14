from datetime import datetime, timedelta
import json

import branca.colormap as cm
import folium
from folium.plugins import Fullscreen, MarkerCluster, MeasureControl, MiniMap, MousePosition
import pandas as pd
import plotly.express as px
import streamlit as st
from streamlit_folium import st_folium

from climate_core import (
    IST,
    NAGPUR_CLIMATE_NORMALS,
    build_prabhag_risk_df,
    compute_indian_cpcb_aqi,
    fetch_openmeteo_history,
    load_active_location_feeds,
    parse_hourly_df,
)
from gis_engine import (
    UPLOAD_SCHEMAS,
    build_printable_html_report,
    build_ward_gis_gdf,
    export_excel_report,
    fetch_nmc_health_facilities,
    fetch_osm_nagpur_features,
    fetch_sheet_aqi_stations,
    fetch_sheet_flood_prone,
    fetch_sheet_hospitals,
    fetch_sheet_water_bodies,
    fetch_sheet_water_logging,
    fetch_sheet_zone_assets,
    fetch_vbd_high_risk,
    load_wards_gdf,
    load_zones_gdf,
    validate_uploaded_csv,
)

# ── Load Live Climate Telemetry & Verified GIS Datasets ───────────────────────
sel_zone, sel_ward, sel_loc, current_w, forecast_w, air_w, om_w, _ = load_active_location_feeds()

if not current_w:
    st.error("Unable to retrieve baseline telemetry for GIS risk mapping.", icon=":material/cloud_off:")
    st.stop()

base_temp = float(current_w.get("main", {}).get("temp", 0))
base_hum = int(current_w.get("main", {}).get("humidity", 0))
h_df = parse_hourly_df(om_w, forecast_w)
base_rain = float(h_df.head(120)["Rainfall (mm)"].sum()) if not h_df.empty else 0.0
air_comp = air_w.get("list", [{}])[0].get("components", {}) if air_w else {}
cpcb = compute_indian_cpcb_aqi(air_comp)

wards_gdf = load_wards_gdf()
zones_gdf = load_zones_gdf()
facilities_df, facilities_source = fetch_nmc_health_facilities()
vbd_df = fetch_vbd_high_risk()
sheet_hospitals_df = fetch_sheet_hospitals()
sheet_flood_df = fetch_sheet_flood_prone()
sheet_waterlog_df = fetch_sheet_water_logging()
sheet_aqi_df = fetch_sheet_aqi_stations()
sheet_water_bodies = fetch_sheet_water_bodies()
sheet_zone_assets = fetch_sheet_zone_assets()
prabhag_df = build_prabhag_risk_df(base_temp, base_rain)

if wards_gdf is None or prabhag_df.empty:
    st.error("NMC 38-Prabhag GIS boundaries could not be loaded from data/gis/.", icon=":material/map:")
    st.stop()

if "gis_uploaded_datasets" not in st.session_state:
    st.session_state["gis_uploaded_datasets"] = {}
uploaded_datasets: dict[str, pd.DataFrame] = st.session_state["gis_uploaded_datasets"]

ward_gis_gdf = build_ward_gis_gdf(wards_gdf, prabhag_df, facilities_df, uploaded_datasets, vbd_df=vbd_df)

# ── Layer Catalog & Session State ─────────────────────────────────────────────
LAYER_GROUPS: dict[str, list[tuple[str, str, float]]] = {
    "Administrative Boundaries": [
        ("ward_boundaries", "NMC 38 Prabhag Boundaries", 0.85),
        ("zone_boundaries", "NMC 10 Zone Boundaries", 0.90),
    ],
    "Climate & Environmental Monitoring": [
        ("temp_choropleth", "Live Temperature Distribution (Est.)", 0.65),
        ("uhi_mapping", "Urban Heat Island (UHI) Mapping", 0.60),
        ("heatwave_vuln", "Heatwave Vulnerability", 0.60),
        ("rainfall_dist", "Rainfall Distribution (5D Forecast)", 0.60),
        ("flood_prone", "Flood-Prone Areas", 0.75),
        ("waterlogging", "Waterlogging Hotspots", 0.80),
        ("aqi_stations", "AQI Monitoring Stations", 0.90),
        ("green_cover", "Green Cover & Vegetation (OSM)", 0.75),
        ("water_bodies", "Rivers, Lakes & Water Bodies (OSM)", 0.80),
    ],
    "Public Health Surveillance": [
        ("uphc_locations", "UPHC Locations (Verified NMC)", 0.95),
        ("uhwc_locations", "UHWC Locations (Verified NMC)", 0.95),
        ("hospitals", "Gov & Private Hospitals", 0.95),
        ("disease_hotspots", "Vector-Borne Disease Hotspots", 0.75),
    ],
    "Population & Vulnerability": [
        ("pop_density", "Population Density", 0.65),
        ("vuln_pop", "Vulnerable Population Distribution", 0.65),
        ("ward_vuln", "Ward-Wise Climate Vulnerability", 0.65),
    ],
    "Emergency Management": [
        ("cooling_centres", "Cooling Centres", 0.95),
        ("emergency_shelters", "Emergency Shelters", 0.95),
        ("emergency_response", "Emergency Response Facilities", 0.95),
    ],
}

DEFAULT_ON = {
    "ward_boundaries",
    "zone_boundaries",
    "temp_choropleth",
    "uphc_locations",
    "uhwc_locations",
    "hospitals",
    "disease_hotspots",
    "flood_prone",
    "waterlogging",
    "aqi_stations",
}

if "gis_layer_state" not in st.session_state:
    st.session_state["gis_layer_state"] = {
        k: (k in DEFAULT_ON) for grp in LAYER_GROUPS.values() for k, _, _ in grp
    }
if "gis_layer_opacity" not in st.session_state:
    st.session_state["gis_layer_opacity"] = {
        k: op for grp in LAYER_GROUPS.values() for k, _, op in grp
    }

# ── Verified KPI Cards ────────────────────────────────────────────────────────
total_zones = int(zones_gdf["zoneNo"].nunique()) if zones_gdf is not None else 10
total_wards = int(ward_gis_gdf["prabhagNo"].nunique())
high_risk_wards = int(ward_gis_gdf["Composite Risk"].isin(["Critical", "High"]).sum())

uploaded_aqi = uploaded_datasets.get("aqi_stations")
active_stations = 1 + len(sheet_aqi_df) + (len(uploaded_aqi) if uploaded_aqi is not None else 0)

uploaded_hosp = uploaded_datasets.get("hospitals")
total_health_facilities = len(facilities_df) + len(sheet_hospitals_df) + (len(uploaded_hosp) if uploaded_hosp is not None else 0)

dis_df = uploaded_datasets.get("disease_surveillance")
vbd_high_wards = int((ward_gis_gdf["vbd_hotspot_count"] >= 6).sum()) if not vbd_df.empty else 0
vbd_total_localities = int(ward_gis_gdf["vbd_hotspot_count"].sum()) if not vbd_df.empty else 0
disease_hotspot_str = (
    f"{vbd_high_wards} high-risk wards" if not vbd_df.empty else "Data Not Available"
)

active_alerts = 0
if base_temp >= 40.0:
    active_alerts += 1
if base_rain >= 30.0:
    active_alerts += 1
if (cpcb.get("aqi") or 0) > 200:
    active_alerts += 1

st.caption(
    f"WGS84 (EPSG:4326) GIS Intelligence · Health Feed: **{facilities_source}** · "
    f"Central Telemetry: **{base_temp:.1f} °C**, **{base_hum}% RH**, **CPCB AQI {cpcb.get('aqi') or 'N/A'}**"
)

with st.grid(4, min_column_width=180, gap="small"):
    st.metric("NMC Zones", f"{total_zones}", delta="Administrative zones", delta_color="blue", icon=":material/account_balance:", border=True, height="stretch")
    st.metric("NMC Wards (Prabhags)", f"{total_wards}", delta="Verified GeoJSON", delta_color="green", icon=":material/map:", border=True, height="stretch")
    st.metric("High / critical risk wards", f"{high_risk_wards} / {total_wards}", delta="Documented risk index", delta_color="red" if high_risk_wards > 8 else "orange", icon=":material/warning:", border=True, height="stretch")
    st.metric("Active monitoring stations", f"{active_stations}", delta="OpenWeather/CPCB + uploaded", delta_color="blue", icon=":material/sensors:", border=True, height="stretch")
    st.metric("Verified health facilities", f"{total_health_facilities}", delta=f"{len(facilities_df[facilities_df['facility_type']=='UPHC']) if not facilities_df.empty else 0} UPHC · {len(facilities_df[facilities_df['facility_type']=='UHWC']) if not facilities_df.empty else 0} UHWC", delta_color="green", icon=":material/local_hospital:", border=True, height="stretch")
    st.metric("Disease hotspots", disease_hotspot_str, delta=f"{vbd_total_localities} Dengue/Chikungunya localities" if not vbd_df.empty else "Upload CSV in Data tab", delta_color="red" if vbd_high_wards > 0 else "off", icon=":material/coronavirus:", border=True, height="stretch")
    st.metric("Active climate alerts", f"{active_alerts}", delta="Heat / Rain / AQI thresholds", delta_color="red" if active_alerts > 0 else "green", icon=":material/notifications_active:", border=True, height="stretch")
    st.metric("Spatial CRS", "EPSG:4326", delta="WGS84 standard", delta_color="blue", icon=":material/public:", border=True, height="stretch")

# ── Top Search, Basemap & Layer Control Panel ─────────────────────────────────
with st.container(border=True):
    search_items = ["All Nagpur (38 Prabhags · 10 Zones)"]
    if zones_gdf is not None:
        for _, zr in zones_gdf.sort_values("zoneNo").iterrows():
            search_items.append(f"Zone: {zr['zoneFullName']}")
    for _, wr in ward_gis_gdf.sort_values("prabhagNo").iterrows():
        search_items.append(f"Ward: {wr['Prabhag']} ({wr['zoneFullName']})")
    if not facilities_df.empty:
        for _, fr in facilities_df.sort_values("name").iterrows():
            search_items.append(f"Facility: {fr['name']} [{fr['facility_type']}]")

    c_srch, c_base = st.columns([1.6, 1.2], gap="small", vertical_alignment="bottom")
    with c_srch:
        search_target = st.selectbox(
            "Search by Zone, Ward (Prabhag), or Health Facility",
            options=search_items,
            index=0,
            key="gis_search_box",
        )
    with c_base:
        basemap_choice = st.segmented_control(
            "Basemap",
            ["Dark", "Light", "Street", "Satellite"],
            default="Dark",
            label_visibility="collapsed",
        ) or "Dark"

    with st.expander("GIS Layer Control Panel (Grouped Categories & Opacity)", expanded=False):
        b1, b2, b3, _ = st.columns([1, 1, 1, 3], gap="small")
        if b1.button("Enable All", width="stretch", key="btn_enable_all"):
            for k in st.session_state["gis_layer_state"]:
                st.session_state["gis_layer_state"][k] = True
            st.rerun()
        if b2.button("Disable All", width="stretch", key="btn_disable_all"):
            for k in st.session_state["gis_layer_state"]:
                st.session_state["gis_layer_state"][k] = False
            st.rerun()
        if b3.button("Reset Defaults", width="stretch", key="btn_reset_layers"):
            for grp in LAYER_GROUPS.values():
                for k, _, op in grp:
                    st.session_state["gis_layer_state"][k] = k in DEFAULT_ON
                    st.session_state["gis_layer_opacity"][k] = op
            st.rerun()

        grp_cols = st.columns(3, gap="medium")
        for idx, (grp_name, items) in enumerate(LAYER_GROUPS.items()):
            with grp_cols[idx % 3]:
                st.markdown(f"**{grp_name}**")
                for key_id, label_txt, _ in items:
                    chk_col, op_col = st.columns([1.4, 1], gap="small", vertical_alignment="center")
                    val = chk_col.checkbox(
                        label_txt,
                        value=st.session_state["gis_layer_state"][key_id],
                        key=f"chk_{key_id}",
                    )
                    st.session_state["gis_layer_state"][key_id] = val
                    if val:
                        st.session_state["gis_layer_opacity"][key_id] = op_col.slider(
                            f"Opacity {key_id}",
                            min_value=0.1,
                            max_value=1.0,
                            value=float(st.session_state["gis_layer_opacity"][key_id]),
                            step=0.05,
                            label_visibility="collapsed",
                            key=f"op_{key_id}",
                        )

# ── Determine Auto-Zoom Center & Highlight Target ─────────────────────────────
map_center = [21.1458, 79.0882]
map_zoom = 12
highlight_prabhag: int | None = None
highlight_zone_no: int | None = None
highlight_facility: dict | None = None

if search_target.startswith("Zone: ") and zones_gdf is not None:
    z_full = search_target.replace("Zone: ", "", 1)
    z_match = zones_gdf[zones_gdf["zoneFullName"] == z_full]
    if not z_match.empty:
        pt = z_match.geometry.iloc[0].centroid
        map_center = [pt.y, pt.x]
        map_zoom = 13
        highlight_zone_no = int(z_match["zoneNo"].iloc[0])
elif search_target.startswith("Ward: "):
    p_name = search_target.replace("Ward: ", "", 1).split(" (")[0]
    w_match = ward_gis_gdf[ward_gis_gdf["Prabhag"] == p_name]
    if not w_match.empty:
        pt = w_match.geometry.iloc[0].centroid
        map_center = [pt.y, pt.x]
        map_zoom = 14
        highlight_prabhag = int(w_match["prabhagNo"].iloc[0])
elif search_target.startswith("Facility: ") and not facilities_df.empty:
    f_name = search_target.replace("Facility: ", "", 1).rsplit(" [", 1)[0]
    f_match = facilities_df[facilities_df["name"] == f_name]
    if not f_match.empty:
        r0 = f_match.iloc[0]
        map_center = [float(r0["lat"]), float(r0["lon"])]
        map_zoom = 16
        highlight_facility = r0.to_dict()

# ── Build Interactive Folium GIS Map ──────────────────────────────────────────
tile_map = {
    "Dark": ("CartoDB dark_matter", "CartoDB Dark Matter"),
    "Light": ("CartoDB positron", "CartoDB Positron"),
    "Street": ("OpenStreetMap", "OpenStreetMap"),
    "Satellite": (
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        "Esri World Imagery",
    ),
}
active_tile, active_tile_name = tile_map[basemap_choice]

m = folium.Map(
    location=map_center,
    zoom_start=map_zoom,
    tiles=None,
    control_scale=True,
)
if basemap_choice == "Satellite":
    folium.TileLayer(tiles=active_tile, attr="Esri World Imagery", name=active_tile_name).add_to(m)
else:
    folium.TileLayer(tiles=active_tile, name=active_tile_name).add_to(m)

# Map Interactive Plugins
Fullscreen(position="topleft").add_to(m)
MiniMap(toggle_display=True, position="bottomleft").add_to(m)
MeasureControl(position="topleft", primary_length_unit="kilometers", primary_area_unit="sqkilometers").add_to(m)
MousePosition(
    position="bottomright",
    separator=" | Lon: ",
    prefix="Lat: ",
    num_digits=5,
).add_to(m)

layers_on = st.session_state["gis_layer_state"]
opacities = st.session_state["gis_layer_opacity"]

# Helper to add Choropleth Polygon Layer
def _add_ward_choropleth(col_name: str, layer_label: str, colors: list[str], vmin: float, vmax: float, opacity: float):
    cmap = cm.LinearColormap(colors=colors, vmin=vmin, vmax=vmax, caption=layer_label)
    fg = folium.FeatureGroup(name=layer_label, show=True)
    folium.GeoJson(
        ward_gis_gdf.__geo_interface__,
        style_function=lambda feat: {
            "fillColor": cmap(feat["properties"].get(col_name) or vmin),
            "color": "#e2e8f0",
            "weight": 1.2,
            "fillOpacity": opacity,
        },
        highlight_function=lambda feat: {
            "weight": 3.0,
            "color": "#2dd4bf",
            "fillOpacity": min(0.95, opacity + 0.2),
        },
        tooltip=folium.GeoJsonTooltip(
            fields=["Prabhag", "Zone", "Temperature (°C)", "5D Rain (mm)", "Drainage Risk", "Composite Risk", "Risk Score", "Total NMC Facilities"],
            aliases=["Ward:", "Zone:", "Est. Temp (°C):", "5D Forecast Rain (mm):", "Drainage Risk:", "Composite Risk:", "Risk Score:", "NMC Health Facilities:"],
            sticky=True,
        ),
    ).add_to(fg)
    fg.add_to(m)
    cmap.add_to(m)


# 1. Climate Choropleth Layers
if layers_on["temp_choropleth"]:
    _add_ward_choropleth(
        "Temperature (°C)", "Est. Temperature (°C)",
        ["#38bdf8", "#2dd4bf", "#facc15", "#f97316", "#ef4444"],
        float(ward_gis_gdf["Temperature (°C)"].min()),
        float(ward_gis_gdf["Temperature (°C)"].max()) + 0.1,
        opacities["temp_choropleth"],
    )

if layers_on["uhi_mapping"]:
    ward_gis_gdf["UHI Anomaly (°C)"] = (ward_gis_gdf["Temperature (°C)"] - base_temp).round(2)
    _add_ward_choropleth(
        "UHI Anomaly (°C)", "Urban Heat Island Anomaly (°C)",
        ["#10b981", "#fef08a", "#fb923c", "#dc2626"],
        -2.5, 3.5, opacities["uhi_mapping"],
    )

if layers_on["heatwave_vuln"] or layers_on["ward_vuln"]:
    _add_ward_choropleth(
        "Risk Score", "Ward Climate Vulnerability Score (0–100)",
        ["#22c55e", "#facc15", "#f97316", "#dc2626"],
        0, 100, opacities["ward_vuln"] if layers_on["ward_vuln"] else opacities["heatwave_vuln"],
    )

if layers_on["rainfall_dist"]:
    _add_ward_choropleth(
        "5D Rain (mm)", "5D Forecast Rainfall (mm)",
        ["#e0f2fe", "#38bdf8", "#2563eb", "#1e3a8a"],
        0, max(5.0, float(ward_gis_gdf["5D Rain (mm)"].max())),
        opacities["rainfall_dist"],
    )

if layers_on["pop_density"] and ward_gis_gdf["Pop Density (/km²)"].notna().any():
    _add_ward_choropleth(
        "Pop Density (/km²)", "Population Density (/km²)",
        ["#f3e8ff", "#c084fc", "#7e22ce"],
        0, float(ward_gis_gdf["Pop Density (/km²)"].max() or 10000),
        opacities["pop_density"],
    )

if layers_on["vuln_pop"] and ward_gis_gdf["vulnerability_index"].notna().any():
    _add_ward_choropleth(
        "vulnerability_index", "Vulnerable Population Index",
        ["#fef3c7", "#f59e0b", "#b91c1c"],
        0, 100, opacities["vuln_pop"],
    )

# 2. Administrative Boundaries
if layers_on["ward_boundaries"]:
    w_op = opacities["ward_boundaries"]
    fg_w = folium.FeatureGroup(name="NMC 38 Prabhag Boundaries", show=True)
    folium.GeoJson(
        ward_gis_gdf.__geo_interface__,
        style_function=lambda feat: {
            "fillColor": "transparent",
            "color": "#2dd4bf" if feat["properties"].get("prabhagNo") == highlight_prabhag else "#cbd5e1",
            "weight": 3.5 if feat["properties"].get("prabhagNo") == highlight_prabhag else 1.3,
            "opacity": w_op,
            "fillOpacity": 0.15 if feat["properties"].get("prabhagNo") == highlight_prabhag else 0.0,
        },
        highlight_function=lambda feat: {"weight": 2.8, "color": "#2dd4bf"},
        tooltip=folium.GeoJsonTooltip(
            fields=["Prabhag", "Zone", "Temperature (°C)", "Composite Risk", "Total NMC Facilities"],
            aliases=["Ward:", "Zone:", "Est. Temp (°C):", "Risk:", "NMC Facilities:"],
        ),
    ).add_to(fg_w)
    fg_w.add_to(m)

if layers_on["zone_boundaries"] and zones_gdf is not None:
    z_op = opacities["zone_boundaries"]
    fg_z = folium.FeatureGroup(name="NMC 10 Zone Boundaries", show=True)
    folium.GeoJson(
        zones_gdf.__geo_interface__,
        style_function=lambda feat: {
            "fillColor": "transparent",
            "color": "#38bdf8" if feat["properties"].get("zoneNo") == highlight_zone_no else "#fbbf24",
            "weight": 4.2 if feat["properties"].get("zoneNo") == highlight_zone_no else 2.8,
            "opacity": z_op,
            "fillOpacity": 0.0,
        },
        tooltip=folium.GeoJsonTooltip(fields=["zoneFullName"], aliases=["NMC Zone:"]),
    ).add_to(fg_z)
    fg_z.add_to(m)

# 3. Verified NMC Health Facilities (Google Sheet: 53 UPHCs + 96 UHWCs)
if (layers_on["uphc_locations"] or layers_on["uhwc_locations"]) and not facilities_df.empty:
    if layers_on["uphc_locations"]:
        uphc_df = facilities_df[facilities_df["facility_type"] == "UPHC"]
        fg_uphc = folium.FeatureGroup(name=f"UPHC Locations ({len(uphc_df)})", show=True)
        mc_uphc = MarkerCluster().add_to(fg_uphc)
        for _, r in uphc_df.iterrows():
            popup_html = (
                f"<b>{r['name']}</b><br/>Type: <b>UPHC</b><br/>"
                f"Zone: {r['zone_name']}<br/>Ward (Prabhag): {r['prabhagNo']}<br/>"
                f"Source: {r['source']}"
            )
            folium.CircleMarker(
                location=[float(r["lat"]), float(r["lon"])],
                radius=6,
                color="#0f172a",
                weight=1.2,
                fill=True,
                fill_color="#2dd4bf",
                fill_opacity=opacities["uphc_locations"],
                popup=folium.Popup(popup_html, max_width=280),
                tooltip=r["name"],
            ).add_to(mc_uphc)
        fg_uphc.add_to(m)

    if layers_on["uhwc_locations"]:
        uhwc_df = facilities_df[facilities_df["facility_type"] == "UHWC"]
        fg_uhwc = folium.FeatureGroup(name=f"UHWC Locations ({len(uhwc_df)})", show=True)
        mc_uhwc = MarkerCluster().add_to(fg_uhwc)
        for _, r in uhwc_df.iterrows():
            popup_html = (
                f"<b>{r['name']}</b><br/>Type: <b>UHWC</b><br/>"
                f"Zone: {r['zone_name']}<br/>Ward (Prabhag): {r['prabhagNo']}<br/>"
                f"Source: {r['source']}"
            )
            folium.CircleMarker(
                location=[float(r["lat"]), float(r["lon"])],
                radius=5,
                color="#0f172a",
                weight=1.0,
                fill=True,
                fill_color="#3b82f6",
                fill_opacity=opacities["uhwc_locations"],
                popup=folium.Popup(popup_html, max_width=280),
                tooltip=r["name"],
            ).add_to(mc_uhwc)
        fg_uhwc.add_to(m)

# 4. AQI Monitoring Stations (Observed Central + Google Sheet + Uploaded)
if layers_on["aqi_stations"]:
    fg_aqi = folium.FeatureGroup(name=f"AQI Monitoring Stations ({1 + len(sheet_aqi_df)})", show=True)
    folium.Marker(
        location=[21.1458, 79.0882],
        icon=folium.Icon(color="purple", icon="cloud", prefix="fa"),
        popup=f"<b>Nagpur Central CPCB/OpenWeather Feed</b><br/>CPCB AQI: <b>{cpcb.get('aqi') or 'N/A'}</b> ({cpcb.get('category')})",
        tooltip=f"Nagpur Central AQI: {cpcb.get('aqi') or 'N/A'}",
    ).add_to(fg_aqi)
    if not sheet_aqi_df.empty:
        for _, r in sheet_aqi_df.iterrows():
            folium.Marker(
                location=[float(r["lat"]), float(r["lon"])],
                icon=folium.Icon(color="cadetblue", icon="cloud", prefix="fa"),
                popup=f"<b>{r['station_name']}</b><br/>Address: {r['address']}<br/>Source: Google Sheet AQI Network",
                tooltip=f"AQI Station: {r['station_name']}",
            ).add_to(fg_aqi)
    if uploaded_aqi is not None and not uploaded_aqi.empty:
        for _, r in uploaded_aqi.iterrows():
            folium.Marker(
                location=[float(r["lat"]), float(r["lon"])],
                icon=folium.Icon(color="blue", icon="cloud", prefix="fa"),
                popup=f"<b>{r['station_name']}</b><br/>AQI: {r['aqi']} · PM2.5: {r['pm25']} · PM10: {r['pm10']}<br/>Source: {r['source']}",
                tooltip=f"{r['station_name']} (AQI {r['aqi']})",
            ).add_to(fg_aqi)
    fg_aqi.add_to(m)

# 5. Water Bodies & Green Cover (Google Sheet Rivers/Lakes + OSM)
if layers_on["water_bodies"]:
    fg_wat = folium.FeatureGroup(name="Rivers, Lakes & Water Bodies", show=True)
    for rv in sheet_water_bodies.get("rivers", []):
        folium.PolyLine(
            locations=[rv["start"], rv["end"]],
            color="#38bdf8",
            weight=4,
            opacity=opacities["water_bodies"],
            tooltip=f"River: {rv['name']}",
        ).add_to(fg_wat)
    for lk in sheet_water_bodies.get("lakes", []):
        folium.CircleMarker(
            location=[lk["lat"], lk["lon"]],
            radius=8, color="#0284c7", weight=2, fill=True, fill_color="#38bdf8",
            fill_opacity=opacities["water_bodies"],
            tooltip=f"Lake: {lk['name']}",
            popup=f"<b>{lk['name']} Lake</b><br/>Source: NMC Google Sheet",
        ).add_to(fg_wat)
    fg_wat.add_to(m)

if layers_on["green_cover"]:
    osm_data = fetch_osm_nagpur_features()
    fg_grn = folium.FeatureGroup(name="Green Cover & Gardens", show=True)
    for item in osm_data.get("green", []):
        folium.CircleMarker(
            location=[item["lat"], item["lon"]],
            radius=6, color="#15803d", fill=True, fill_color="#22c55e",
            fill_opacity=opacities["green_cover"],
            tooltip=f"Green (OSM): {item['name']}",
        ).add_to(fg_grn)
    gardens_df = sheet_zone_assets.get("garden", pd.DataFrame())
    if not gardens_df.empty and zones_gdf is not None:
        for z_no, grp in gardens_df.groupby("zone_no"):
            zm = zones_gdf[zones_gdf["zoneNo"] == int(z_no)]
            if not zm.empty:
                pt = zm.geometry.iloc[0].centroid
                sample_names = ", ".join(grp["place"].astype(str).head(6).tolist())
                folium.CircleMarker(
                    location=[pt.y + 0.003, pt.x - 0.003],
                    radius=9, color="#14532d", weight=2, fill=True, fill_color="#4ade80",
                    fill_opacity=opacities["green_cover"],
                    tooltip=f"Zone {int(z_no)} Gardens ({len(grp)})",
                    popup=f"<b>Zone {int(z_no)} Gardens: {len(grp)}</b><br/>Examples: {sample_names}",
                ).add_to(fg_grn)
    fg_grn.add_to(m)

# 6. Optional Uploaded Point Layers (Hospitals, Flood/Waterlogging, Emergency, Disease)
def _plot_uploaded_points(dataset_key: str, layer_name: str, color: str, filter_col: str | None = None, filter_val: str | None = None, op_key: str = ""):
    df_u = uploaded_datasets.get(dataset_key)
    if df_u is None or df_u.empty:
        return
    sub = df_u[df_u[filter_col].astype(str).str.lower() == filter_val.lower()] if (filter_col and filter_val) else df_u
    if sub.empty:
        return
    fg = folium.FeatureGroup(name=f"{layer_name} ({len(sub)})", show=True)
    for _, r in sub.iterrows():
        folium.CircleMarker(
            location=[float(r["lat"]), float(r["lon"])],
            radius=7, color="#ffffff", weight=1.2, fill=True, fill_color=color,
            fill_opacity=opacities.get(op_key, 0.85),
            tooltip=str(r.get("name", layer_name)),
            popup="<br>".join(f"<b>{c}:</b> {r[c]}" for c in sub.columns),
        ).add_to(fg)
    fg.add_to(m)

if layers_on["hospitals"]:
    if not sheet_hospitals_df.empty:
        fg_sh = folium.FeatureGroup(name=f"NMC & Govt Hospitals ({len(sheet_hospitals_df)})", show=True)
        for _, r in sheet_hospitals_df.iterrows():
            folium.Marker(
                location=[float(r["lat"]), float(r["lon"])],
                icon=folium.Icon(color="pink", icon="plus-sign", prefix="glyphicon"),
                popup=f"<b>{r['name']}</b><br/>Type: {r['type']}<br/>Zone: {r['zone']}<br/>Address: {r['address']}",
                tooltip=f"{r['name']} ({r['type']})",
            ).add_to(fg_sh)
        fg_sh.add_to(m)
    _plot_uploaded_points("hospitals", "Uploaded Hospitals", "#ec4899", op_key="hospitals")

if layers_on["flood_prone"]:
    if not sheet_flood_df.empty:
        fg_fl = folium.FeatureGroup(name=f"Flood-Prone Areas ({len(sheet_flood_df)})", show=True)
        for _, r in sheet_flood_df.iterrows():
            folium.CircleMarker(
                location=[float(r["lat"]), float(r["lon"])],
                radius=9, color="#1d4ed8", weight=2, fill=True, fill_color="#3b82f6",
                fill_opacity=opacities["flood_prone"],
                popup=f"<b>Flood-Prone Area: {r['name']}</b><br/>Address: {r['address']}<br/>Source: NMC Google Sheet",
                tooltip=f"Flood-Prone: {r['name']}",
            ).add_to(fg_fl)
        fg_fl.add_to(m)
    _plot_uploaded_points("flood_waterlogging", "Uploaded Flood-Prone Areas", "#3b82f6", "category", "Flood-Prone", "flood_prone")

if layers_on["waterlogging"]:
    if not sheet_waterlog_df.empty:
        fg_wl = folium.FeatureGroup(name=f"Waterlogging Hotspots ({len(sheet_waterlog_df)})", show=True)
        ward_centroids = {
            int(wr["prabhagNo"]): (wr.geometry.centroid.y, wr.geometry.centroid.x)
            for _, wr in ward_gis_gdf.iterrows()
        }
        seen_w: dict[int, int] = {}
        for _, r in sheet_waterlog_df.iterrows():
            pno = int(r["prabhagNo"])
            if pno in ward_centroids:
                cy, cx = ward_centroids[pno]
                k = seen_w.get(pno, 0)
                seen_w[pno] = k + 1
                lat_j = cy + ((k % 3) - 1) * 0.0022
                lon_j = cx + ((k // 3) - 0.5) * 0.0022
                folium.CircleMarker(
                    location=[lat_j, lon_j],
                    radius=7, color="#9a3412", weight=1.5, fill=True, fill_color="#f97316",
                    fill_opacity=opacities["waterlogging"],
                    popup=f"<b>Waterlogging Hotspot: {r['name']}</b><br/>Ward (Prabhag): {pno} · Zone: {r['zone_no']}<br/>Address: {r['address']}",
                    tooltip=f"Waterlogging: {r['name']} (Prabhag {pno})",
                ).add_to(fg_wl)
        fg_wl.add_to(m)
    _plot_uploaded_points("flood_waterlogging", "Uploaded Waterlogging Hotspots", "#f97316", "category", "Waterlogging", "waterlogging")

if layers_on["cooling_centres"]:
    cw_df = sheet_zone_assets.get("cold_ward", pd.DataFrame())
    if not cw_df.empty and zones_gdf is not None:
        fg_cw = folium.FeatureGroup(name=f"MNC Cold Wards ({len(cw_df)})", show=True)
        for z_no, grp in cw_df.groupby("zone_no"):
            zm = zones_gdf[zones_gdf["zoneNo"] == int(z_no)]
            if not zm.empty:
                pt = zm.geometry.iloc[0].centroid
                places_html = "<br>".join(f"• {x}" for x in grp["place"].astype(str).tolist())
                folium.Marker(
                    location=[pt.y - 0.003, pt.x + 0.003],
                    icon=folium.Icon(color="blue", icon="snowflake", prefix="fa"),
                    popup=f"<b>Zone {int(z_no)} MNC Cold Wards ({len(grp)})</b><br/>{places_html}",
                    tooltip=f"Cold Wards (Zone {int(z_no)}): {len(grp)}",
                ).add_to(fg_cw)
        fg_cw.add_to(m)
    _plot_uploaded_points("emergency_facilities", "Uploaded Cooling Centres", "#06b6d4", "category", "Cooling Centre", "cooling_centres")

if layers_on["emergency_shelters"]:
    rp_df = sheet_zone_assets.get("rest_place", pd.DataFrame())
    if not rp_df.empty and zones_gdf is not None:
        fg_rp = folium.FeatureGroup(name=f"Emergency Rest Places ({len(rp_df)})", show=True)
        for z_no, grp in rp_df.groupby("zone_no"):
            zm = zones_gdf[zones_gdf["zoneNo"] == int(z_no)]
            if not zm.empty:
                pt = zm.geometry.iloc[0].centroid
                folium.CircleMarker(
                    location=[pt.y + 0.004, pt.x + 0.004],
                    radius=9, color="#065f46", weight=2, fill=True, fill_color="#10b981",
                    fill_opacity=opacities["emergency_shelters"],
                    popup=f"<b>Zone {int(z_no)} Rest Places / Shelters: {len(grp)}</b><br/>Examples: {', '.join(grp['place'].astype(str).head(5))}",
                    tooltip=f"Rest Places (Zone {int(z_no)}): {len(grp)}",
                ).add_to(fg_rp)
        fg_rp.add_to(m)
    _plot_uploaded_points("emergency_facilities", "Uploaded Emergency Shelters", "#10b981", "category", "Emergency Shelter", "emergency_shelters")

if layers_on["emergency_response"]:
    _plot_uploaded_points("emergency_facilities", "Emergency Response", "#ef4444", "category", "Emergency Response", "emergency_response")

# 6. Vector-Borne Disease High-Risk Areas (Verified Google Sheet + Uploaded)
if layers_on["disease_hotspots"]:
    if not vbd_df.empty:
        vbd_op = opacities["disease_hotspots"]
        fg_vbd = folium.FeatureGroup(name="VBD High-Risk Areas (Dengue & Chikungunya)", show=True)
        vbd_colors = {"Critical": "#ef4444", "High": "#f97316", "Moderate": "#f59e0b", "Low": "#22c55e"}
        for _, wr in ward_gis_gdf.iterrows():
            cnt = int(wr.get("vbd_hotspot_count", 0))
            if cnt <= 0:
                continue
            lvl = str(wr.get("vbd_risk_level", "Moderate"))
            col = vbd_colors.get(lvl, "#f97316")
            pt = wr.geometry.centroid
            popup_html = (
                f"<b>{wr['Prabhag']} ({wr['Zone']})</b><br/>"
                f"<b>VBD Risk Level:</b> <span style='color:{col}'><b>{lvl}</b></span> ({cnt} localities)<br/>"
                f"<b>High Risk for Dengue ({wr['dengue_count']}):</b> {wr['dengue_areas']}<br/>"
                f"<b>High Risk for Chikungunya ({wr['chikungunya_count']}):</b> {wr['chikungunya_areas']}"
            )
            folium.CircleMarker(
                location=[pt.y, pt.x],
                radius=max(6, min(16, 4 + cnt)),
                color="#ffffff",
                weight=1.5,
                fill=True,
                fill_color=col,
                fill_opacity=vbd_op,
                popup=folium.Popup(popup_html, max_width=340),
                tooltip=f"VBD {lvl}: {wr['Prabhag']} ({cnt} Dengue/Chikungunya areas)",
            ).add_to(fg_vbd)
        fg_vbd.add_to(m)

    if dis_df is not None and not dis_df.empty:
        dis_wards = ward_gis_gdf[ward_gis_gdf["Disease Cases"].fillna(0) > 0]
        if not dis_wards.empty:
            _add_ward_choropleth(
                "Disease Cases", "Uploaded Disease Cases",
                ["#fef08a", "#f97316", "#b91c1c"],
                0, float(dis_wards["Disease Cases"].max()), opacities["disease_hotspots"],
            )

if highlight_facility:
    folium.Marker(
        location=[float(highlight_facility["lat"]), float(highlight_facility["lon"])],
        icon=folium.Icon(color="green", icon="star", prefix="fa"),
        popup=f"<b>{highlight_facility['name']}</b><br/>{highlight_facility['facility_type']}",
        tooltip=f"Selected: {highlight_facility['name']}",
    ).add_to(m)

folium.LayerControl(collapsed=True).add_to(m)

# Render Full-Width Folium Map
with st.container(border=True):
    st_folium(m, width=None, use_container_width=True, height=650, returned_objects=[])

# Show missing dataset notices clearly only for layers still needing upload
missing_layer_msgs = []
if (layers_on["pop_density"] or layers_on["vuln_pop"]) and "population_vulnerability" not in uploaded_datasets:
    missing_layer_msgs.append("Ward-level Population / Vulnerability layers: **Data Not Available** — upload `population_vulnerability.csv` in **Data Management**.")
if layers_on["emergency_response"] and "emergency_facilities" not in uploaded_datasets:
    missing_layer_msgs.append("Emergency Response layer: **Data Not Available** — upload `emergency_facilities.csv` in **Data Management**.")

if missing_layer_msgs:
    st.info(" · ".join(missing_layer_msgs), icon=":material/info:")

# ── Advanced Analytics, Data Management & Reporting Tabs ──────────────────────
st.divider()
tab_rank, tab_zone, tab_corr, tab_hist, tab_data, tab_rep = st.tabs([
    "Ward Risk Ranking",
    "Zone Comparison",
    "Climate & Disease Correlation",
    "Historical & Time-Lapse",
    "Data Management (Uploads)",
    "Reports & Exports",
])

with tab_rank:
    st.markdown("**Documented Risk Methodology:** `Risk Score = 0.45 × Normalized Est. Temp + 0.35 × Drainage Risk + 0.20 × Forecast 5D Rain`. Central weather & UPHC/UHWC locations are **Observed**; ward thermal/rain values are **Estimated / Forecast**.")
    ranked = ward_gis_gdf.sort_values("Risk Score", ascending=False)
    fig_rank = px.bar(
        ranked.head(20),
        x="Risk Score",
        y="Prabhag",
        color="Composite Risk",
        orientation="h",
        color_discrete_map={"Critical": "#ef4444", "High": "#f97316", "Moderate": "#f59e0b", "Low": "#22c55e"},
        title="Top 20 Nagpur Prabhags by Composite Climate Risk Score",
        hover_data=["Zone", "Temperature (°C)", "5D Rain (mm)", "Total NMC Facilities"],
    )
    fig_rank.update_layout(yaxis=dict(autorange="reversed"), height=480, margin=dict(l=10, r=10, t=40, b=10))
    st.plotly_chart(fig_rank, width="stretch", alt="Ward-wise composite climate risk ranking bar chart")

with tab_zone:
    zone_summary = (
        ward_gis_gdf.groupby("Zone", as_index=False)
        .agg(
            Prabhags=("prabhagNo", "count"),
            Avg_Temp_C=("Temperature (°C)", "mean"),
            Max_Rain_mm=("5D Rain (mm)", "max"),
            Avg_Risk_Score=("Risk Score", "mean"),
            High_Risk_Wards=("Composite Risk", lambda s: int(s.isin(["Critical", "High"]).sum())),
            UPHCs=("UPHC Count", "sum"),
            UHWCs=("UHWC Count", "sum"),
            Total_NMC_Facilities=("Total NMC Facilities", "sum"),
        )
        .round(2)
        .sort_values("Avg_Risk_Score", ascending=False)
    )
    fig_z = px.bar(
        zone_summary,
        x="Zone",
        y=["Avg_Risk_Score", "Total_NMC_Facilities"],
        barmode="group",
        title="10-Zone Comparative Risk Score vs Verified NMC Health Facilities",
    )
    fig_z.update_layout(height=380, margin=dict(l=10, r=10, t=40, b=10))
    st.plotly_chart(fig_z, width="stretch", alt="Zone-wise comparative risk and health facility coverage")
    st.dataframe(zone_summary, hide_index=True, width="stretch", alt="Zone-wise comparative summary table")

with tab_corr:
    if not vbd_df.empty:
        fig_vbd = px.scatter(
            ward_gis_gdf,
            x="Temperature (°C)",
            y="vbd_hotspot_count",
            size="5D Rain (mm)",
            color="vbd_risk_level",
            color_discrete_map={"Critical": "#ef4444", "High": "#f97316", "Moderate": "#f59e0b", "Low": "#22c55e"},
            hover_name="Prabhag",
            hover_data=["Zone", "dengue_count", "chikungunya_count"],
            title="Ward Climate vs Verified VBD High-Risk Localities (Dengue & Chikungunya)",
        )
        st.plotly_chart(fig_vbd, width="stretch", alt="Climate vs VBD high-risk localities scatter plot")
        st.dataframe(
            ward_gis_gdf[["Prabhag", "Zone", "vbd_risk_level", "dengue_count", "chikungunya_count", "dengue_areas", "chikungunya_areas"]],
            hide_index=True,
            width="stretch",
            alt="Ward-wise VBD High Risk Areas for Dengue and Chikungunya",
        )
    if dis_df is not None and not dis_df.empty:
        corr_df = ward_gis_gdf[ward_gis_gdf["Disease Cases"].notna()].copy()
        y_col = "Incidence (/10k)" if corr_df["Incidence (/10k)"].notna().any() else "Disease Cases"
        fig_c = px.scatter(
            corr_df,
            x="Temperature (°C)",
            y=y_col,
            size="5D Rain (mm)",
            color="Zone",
            hover_name="Prabhag",
            title=f"Ward Climate vs {y_col} (Uploaded Surveillance)",
        )
        st.plotly_chart(fig_c, width="stretch", alt="Climate and disease correlation scatter plot")
    elif vbd_df.empty:
        st.warning(
            "Vector-borne disease surveillance data is **Not Available**. Upload authorized, aggregated, de-identified `disease_surveillance.csv` in the **Data Management** tab.",
            icon=":material/coronavirus:",
        )

with tab_hist:
    today_ist = datetime.now(IST).date()
    hist_df = fetch_openmeteo_history(21.1458, 79.0882, today_ist - timedelta(days=30), today_ist - timedelta(days=1))
    if not hist_df.empty:
        fig_h = px.line(
            hist_df,
            x="DateLabel",
            y=["Mean Temp (°C)", "Normal Mean (°C)"],
            markers=True,
            title="Observed 30-Day Mean Temperature vs 30-Year IMD Climatological Normal",
        )
        st.plotly_chart(fig_h, width="stretch", alt="Historical temperature vs IMD normal comparison")
    if not h_df.empty:
        tl_rows = []
        for _, hr in h_df.head(24).iterrows():
            for _, wr in ward_gis_gdf.iloc[::3].iterrows():
                tl_rows.append({
                    "Time": hr["TimeLabel"],
                    "Prabhag": wr["Prabhag"],
                    "lat": wr.geometry.centroid.y,
                    "lon": wr.geometry.centroid.x,
                    "Est. Temp (°C)": round(float(hr["Temperature (°C)"]) + (float(wr["Temperature (°C)"]) - base_temp), 1),
                })
        tl_df = pd.DataFrame(tl_rows)
        fig_tl = px.scatter_map(
            tl_df,
            lat="lat",
            lon="lon",
            color="Est. Temp (°C)",
            animation_frame="Time",
            hover_name="Prabhag",
            color_continuous_scale="Turbo",
            zoom=10.8,
            center={"lat": 21.1458, "lon": 79.0882},
            title="24-Hour Spatial Thermal Time-Lapse (Forecast)",
        )
        fig_tl.update_layout(height=420, margin=dict(l=0, r=0, t=40, b=0), map_style="carto-darkmatter")
        st.plotly_chart(fig_tl, width="stretch", alt="24-hour spatial thermal time-lapse animation")

with tab_data:
    st.markdown("Upload authorized, aggregated, de-identified datasets (WGS84 `EPSG:4326`). All uploads are validated for required columns, Nagpur coordinate bounds, dates, missing values, and duplicates.")
    schema_key = st.selectbox(
        "Select dataset type to upload or download template",
        options=list(UPLOAD_SCHEMAS.keys()),
        format_func=lambda k: UPLOAD_SCHEMAS[k]["label"],
    )
    spec = UPLOAD_SCHEMAS[schema_key]
    st.caption(f"Required columns: `{', '.join(spec['required'])}`")
    st.download_button(
        f"Download {spec['label']} sample CSV",
        data=pd.DataFrame(spec["sample"]).to_csv(index=False),
        file_name=f"sample_{schema_key}.csv",
        mime="text/csv",
        icon=":material/download:",
    )
    up_file = st.file_uploader(f"Upload {spec['label']} CSV", type=["csv"], key=f"up_{schema_key}")
    if up_file is not None:
        raw_up = pd.read_csv(up_file)
        clean_df, report = validate_uploaded_csv(raw_up, schema_key)
        if not report["ok"]:
            st.error(report["error"], icon=":material/error:")
        else:
            st.session_state["gis_uploaded_datasets"][schema_key] = clean_df
            st.success(
                f"Validated **{report['valid_rows']}** rows "
                f"(dropped {report['invalid_dropped']} invalid/out-of-bounds, {report['duplicates_removed']} duplicates).",
                icon=":material/check_circle:",
            )

with tab_rep:
    export_wards = pd.DataFrame(ward_gis_gdf.drop(columns=["geometry"]))
    zone_summary_rep = (
        ward_gis_gdf.groupby("Zone", as_index=False)
        .agg(
            Prabhags=("prabhagNo", "count"),
            Avg_Temp_C=("Temperature (°C)", "mean"),
            Max_Rain_mm=("5D Rain (mm)", "max"),
            Avg_Risk_Score=("Risk Score", "mean"),
            Total_NMC_Facilities=("Total NMC Facilities", "sum"),
        )
        .round(2)
    )
    provenance_rows = [
        {"Dataset": "NMC 38 Prabhag Boundaries", "Type": "Observed / Official GIS", "CRS": "EPSG:4326"},
        {"Dataset": "NMC UPHC & UHWC Facilities (149)", "Type": f"Observed ({facilities_source})", "CRS": "EPSG:4326"},
        {"Dataset": "Central Weather & CPCB AQI", "Type": "Observed Live Feed", "CRS": "EPSG:4326"},
        {"Dataset": "Ward Temp & 5D Rain", "Type": "Estimated / Forecast Spatial Model", "CRS": "EPSG:4326"},
    ]
    c_e1, c_e2, c_e3, c_e4 = st.columns(4, gap="small")
    c_e1.download_button(
        "Download Ward Risk CSV",
        data=export_wards.to_csv(index=False),
        file_name="nagpur_ward_gis_risk.csv",
        mime="text/csv",
        icon=":material/download:",
        width="stretch",
    )
    c_e2.download_button(
        "Download Excel Report (.xlsx)",
        data=export_excel_report(export_wards, zone_summary_rep, facilities_df, provenance_rows),
        file_name="nagpur_climate_health_gis_report.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        icon=":material/table_view:",
        width="stretch",
    )
    c_e3.download_button(
        "Download Enriched GeoJSON",
        data=ward_gis_gdf.to_json(),
        file_name="nagpur_wards_enriched.geojson",
        mime="application/geo+json",
        icon=":material/layers:",
        width="stretch",
    )
    c_e4.download_button(
        "Download Printable GIS Report",
        data=build_printable_html_report(
            {"scope": sel_zone, "zones": total_zones, "wards": total_wards, "high_risk": high_risk_wards, "facilities": total_health_facilities},
            zone_summary_rep,
            export_wards,
        ),
        file_name="nagpur_gis_report.html",
        mime="text/html",
        icon=":material/print:",
        width="stretch",
    )
