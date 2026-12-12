import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from climate_core import (
    NAGPUR_ZONES_WARDS,
    build_prabhag_risk_df,
    load_active_location_feeds,
    load_nmc_geojson,
    load_nmc_zone_boundaries,
    parse_hourly_df,
)

sel_zone, sel_ward, sel_loc, current_w, forecast_w, _, om_w, _ = load_active_location_feeds()

if not current_w:
    st.error("Unable to retrieve baseline telemetry for risk mapping.", icon=":material/cloud_off:")
    st.stop()

base_temp = float(current_w.get("main", {}).get("temp", 0))
h_df = parse_hourly_df(om_w, forecast_w)
base_rain = float(h_df.head(120)["Rainfall (mm)"].sum()) if not h_df.empty else 0.0

# ── Load 38-Prabhag GIS boundaries & risk dataset ─────────────────────────────
geojson_data = load_nmc_geojson(simplified=True)
zone_boundaries = load_nmc_zone_boundaries()
prabhag_df = build_prabhag_risk_df(base_temp, base_rain)

# ── Landmark ward points (for Ward Point Map / fallback) ──────────────────────
rows = []
for z_name, wards_dict in NAGPUR_ZONES_WARDS.items():
    if z_name == "All Nagpur (City Core)":
        continue
    for w_name, meta in wards_dict.items():
        w_temp = round(base_temp + meta["temp_offset"], 1)
        w_rain = round(max(0.0, base_rain + meta["rain_offset"]), 1)
        if meta["drainage_risk"] == "Critical" or w_temp >= 43.0:
            comp_risk = "Critical"
        elif meta["drainage_risk"] == "High" or w_temp >= 40.0:
            comp_risk = "High"
        elif meta["drainage_risk"] == "Moderate":
            comp_risk = "Moderate"
        else:
            comp_risk = "Low"
        rows.append({
            "Zone": z_name,
            "Ward": w_name,
            "Land Use": meta["type"],
            "Elevation (m)": meta["elev_m"],
            "Temperature (°C)": w_temp,
            "5D Rain (mm)": w_rain,
            "Drainage Risk": meta["drainage_risk"],
            "Composite Risk": comp_risk,
            "Marker Size": max(8.0, w_rain + 10.0),
            "lat": meta["lat"],
            "lon": meta["lon"],
        })

z_df = pd.DataFrame(rows)
view_wards_df = z_df if sel_zone == "All Nagpur (City Core)" else z_df[z_df["Zone"] == sel_zone]

if not prabhag_df.empty:
    view_p_df = (
        prabhag_df
        if sel_zone == "All Nagpur (City Core)"
        else prabhag_df[prabhag_df["Zone"] == sel_zone]
    )
    if view_p_df.empty:
        view_p_df = prabhag_df
else:
    view_p_df = pd.DataFrame()

active_df = view_p_df if not view_p_df.empty else view_wards_df
entity_col = "Prabhag" if not view_p_df.empty else "Ward"

hottest_row = active_df.sort_values(by="Temperature (°C)", ascending=False).iloc[0]
coolest_row = active_df.sort_values(by="Temperature (°C)", ascending=True).iloc[0]
crit_count = int((active_df["Composite Risk"].isin(["Critical", "High"])).sum())
uhi_delta = round(float(active_df["Temperature (°C)"].max() - active_df["Temperature (°C)"].min()), 1)

with st.grid(4, min_column_width=200, gap="small"):
    st.metric(
        "Peak thermal ward",
        str(hottest_row[entity_col]),
        delta=f"{hottest_row['Temperature (°C)']:.1f} °C",
        delta_color="red" if hottest_row["Temperature (°C)"] >= 40 else "orange",
        icon=":material/local_fire_department:",
        border=True,
        height="stretch",
    )
    st.metric(
        "Coolest ward",
        str(coolest_row[entity_col]),
        delta=f"{coolest_row['Temperature (°C)']:.1f} °C",
        delta_color="green",
        icon=":material/park:",
        border=True,
        height="stretch",
    )
    st.metric(
        "High / critical risk wards",
        f"{crit_count} / {len(active_df)}",
        delta="Flood & heat exposure",
        delta_color="red" if crit_count > 5 else "yellow",
        icon=":material/warning:",
        border=True,
        height="stretch",
    )
    st.metric(
        "Urban heat island delta",
        f"{uhi_delta:.1f} °C",
        delta="Spatial variance",
        delta_color="orange" if uhi_delta >= 3.5 else "blue",
        icon=":material/thermostat:",
        border=True,
        height="stretch",
    )

view_options = ["Prabhag Boundary Map (38 Wards)", "Ward Point Map", "Live Weather Radar & Satellite"]
if geojson_data is None or view_p_df.empty:
    view_options = ["Ward Point Map", "Live Weather Radar & Satellite"]

map_mode = st.segmented_control(
    "Geospatial view mode",
    view_options,
    default=view_options[0],
    label_visibility="collapsed",
) or view_options[0]

# ══════════════════════════════════════════════════════════════════════════════
# MODE 1: FULL-WIDTH 38-PRABHAG BOUNDARY MAP WITH AREA SEARCH & VISUAL EFFECTS
# ══════════════════════════════════════════════════════════════════════════════
if map_mode == "Prabhag Boundary Map (38 Wards)" and geojson_data is not None and not view_p_df.empty:
    with st.container(border=True):
        # ── Area Search + Layer Controls ─────────────────────────────────────
        search_options = ["All Areas (Full View)"]
        zone_names_in_view = sorted(view_p_df["Zone"].unique().tolist())
        for zn in zone_names_in_view:
            search_options.append(f"Zone: {zn}")
        for _, r in view_p_df.iterrows():
            search_options.append(f"Ward: {r['Prabhag']} · {r['Zone']}")

        c_search, c_layer, c_base = st.columns([1.4, 1.5, 0.8], gap="small", vertical_alignment="bottom")
        with c_search:
            area_query = st.selectbox(
                "Search & focus area (Zone or Ward)",
                options=search_options,
                index=0,
                placeholder="Type zone or prabhag number...",
                key="risk_map_area_search",
            )
        with c_layer:
            layer_choice = st.segmented_control(
                "Map metric layer",
                ["Risk Score", "Temperature (°C)", "5D Rain (mm)", "Composite Risk", "NMC Zone"],
                default="Risk Score",
                label_visibility="collapsed",
            ) or "Risk Score"
        with c_base:
            basemap_choice = st.segmented_control(
                "Basemap",
                ["carto-darkmatter", "carto-positron", "open-street-map"],
                default="carto-darkmatter",
                format_func=lambda s: {"carto-darkmatter": "Dark", "carto-positron": "Light", "open-street-map": "Street"}[s],
                label_visibility="collapsed",
            ) or "carto-darkmatter"

        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            boundary_overlays = st.pills(
                "Map effects & boundaries",
                ["Zone Glow Borders", "Ward Borders", "Risk Hotspots", "Zone Labels", "Ward Labels"],
                default=["Zone Glow Borders", "Ward Borders", "Risk Hotspots", "Zone Labels"],
                selection_mode="multi",
                label_visibility="collapsed",
            )
            st.download_button(
                "Export CSV",
                data=view_p_df.to_csv(index=False),
                file_name="nagpur_prabhag_climate_risk.csv",
                mime="text/csv",
                icon=":material/download:",
                width="content",
            )

        show_zone_borders = "Zone Glow Borders" in boundary_overlays
        show_ward_borders = "Ward Borders" in boundary_overlays
        show_hotspots = "Risk Hotspots" in boundary_overlays
        show_zone_labels = "Zone Labels" in boundary_overlays
        show_ward_labels = "Ward Labels" in boundary_overlays

        # ── Resolve Area Search Focus ────────────────────────────────────────
        focus_df = view_p_df
        focus_type = "all"
        if area_query.startswith("Zone: "):
            target_zone = area_query.replace("Zone: ", "", 1)
            focus_df = view_p_df[view_p_df["Zone"] == target_zone]
            focus_type = "zone"
        elif area_query.startswith("Ward: "):
            target_prabhag = area_query.replace("Ward: ", "", 1).split(" · ")[0]
            focus_df = view_p_df[view_p_df["Prabhag"] == target_prabhag]
            focus_type = "ward"

        if focus_df.empty:
            focus_df = view_p_df
            focus_type = "all"

        center_lat = float(focus_df["lat"].mean())
        center_lon = float(focus_df["lon"].mean())
        if focus_type == "ward":
            zoom_lvl = 13.4
        elif focus_type == "zone" or sel_zone != "All Nagpur (City Core)":
            zoom_lvl = 12.4
        else:
            zoom_lvl = 11.4

        # Filter GeoJSON features when sidebar Zone is active
        if sel_zone == "All Nagpur (City Core)":
            filtered_geojson = geojson_data
            active_zone_nos = sorted(zone_boundaries.keys())
        else:
            allowed_nos = set(view_p_df["prabhagNo"].tolist())
            filtered_geojson = {
                "type": "FeatureCollection",
                "features": [
                    f for f in geojson_data.get("features", [])
                    if int(f.get("properties", {}).get("prabhagNo", -1)) in allowed_nos
                ],
            }
            active_zone_nos = sorted(view_p_df["Zone No"].unique().tolist())

        # Show concise inline summary banner when an area is searched
        if focus_type != "all":
            if focus_type == "ward":
                r0 = focus_df.iloc[0]
                st.info(
                    f"**{r0['Prabhag']}** ({r0['Zone']}) — Temp: **{r0['Temperature (°C)']:.1f} °C** · "
                    f"5D Rain: **{r0['5D Rain (mm)']:.1f} mm** · Drainage: **{r0['Drainage Risk']}** · "
                    f"Composite Risk: **{r0['Composite Risk']}** (Score: **{r0['Risk Score']}**)",
                    icon=":material/my_location:",
                )
            else:
                st.info(
                    f"**{focus_df.iloc[0]['Zone']}** ({len(focus_df)} Prabhags) — "
                    f"Avg Temp: **{focus_df['Temperature (°C)'].mean():.1f} °C** · "
                    f"Max Risk Score: **{focus_df['Risk Score'].max():.1f}**",
                    icon=":material/my_location:",
                )

        common_kwargs = dict(
            data_frame=view_p_df,
            geojson=filtered_geojson,
            locations="prabhagNo",
            featureidkey="properties.prabhagNo",
            hover_name="Prabhag",
            hover_data={
                "prabhagNo": False,
                "Zone": True,
                "Temperature (°C)": True,
                "5D Rain (mm)": True,
                "Drainage Risk": True,
                "Composite Risk": True,
                "Risk Score": True,
            },
            center={"lat": center_lat, "lon": center_lon},
            zoom=zoom_lvl,
            opacity=0.45 if focus_type != "all" else 0.72,
        )

        if layer_choice == "Composite Risk":
            fig_poly = px.choropleth_map(
                **common_kwargs,
                color="Composite Risk",
                color_discrete_map={
                    "Low": "#22c55e",
                    "Moderate": "#f59e0b",
                    "High": "#f97316",
                    "Critical": "#ef4444",
                },
                category_orders={"Composite Risk": ["Critical", "High", "Moderate", "Low"]},
            )
        elif layer_choice == "NMC Zone":
            fig_poly = px.choropleth_map(
                **common_kwargs,
                color="Zone",
                color_discrete_sequence=px.colors.qualitative.Bold,
            )
        else:
            scale_map = {
                "Risk Score": "YlOrRd",
                "Temperature (°C)": "Turbo",
                "5D Rain (mm)": "Blues",
            }
            fig_poly = px.choropleth_map(
                **common_kwargs,
                color=layer_choice,
                color_continuous_scale=scale_map.get(layer_choice, "Turbo"),
            )

        is_dark = basemap_choice == "carto-darkmatter"
        ward_line_color = "rgba(255,255,255,0.88)" if is_dark else "rgba(15,23,42,0.8)"
        fig_poly.update_traces(
            marker_line_width=1.6 if show_ward_borders else 0.0,
            marker_line_color=ward_line_color,
        )

        # ── Effect 1: Glowing Zone Outer Boundaries (double-stroke halo + crisp core) ──
        if show_zone_borders and zone_boundaries:
            z_lats: list = []
            z_lons: list = []
            for z_no in active_zone_nos:
                zb = zone_boundaries.get(z_no)
                if zb:
                    z_lats.extend(zb["lats"])
                    z_lons.extend(zb["lons"])
            glow_color = "rgba(251,191,36,0.28)" if is_dark else "rgba(220,38,38,0.25)"
            core_color = "#fbbf24" if is_dark else "#b91c1c"
            fig_poly.add_trace(
                go.Scattermap(
                    lat=z_lats, lon=z_lons, mode="lines",
                    line=dict(width=7.0, color=glow_color),
                    hoverinfo="skip", showlegend=False,
                )
            )
            fig_poly.add_trace(
                go.Scattermap(
                    lat=z_lats, lon=z_lons, mode="lines",
                    line=dict(width=2.8, color=core_color),
                    name="Zone Boundaries", hoverinfo="skip", showlegend=True,
                )
            )

        # ── Effect 2: Risk Hotspot Halo Rings for High / Critical Prabhags ──
        if show_hotspots:
            hot_df = view_p_df[view_p_df["Composite Risk"].isin(["Critical", "High"])]
            if not hot_df.empty:
                fig_poly.add_trace(
                    go.Scattermap(
                        lat=hot_df["lat"].tolist(),
                        lon=hot_df["lon"].tolist(),
                        mode="markers",
                        marker=dict(
                            size=24,
                            color=["rgba(239,68,68,0.35)" if r == "Critical" else "rgba(249,115,22,0.30)" for r in hot_df["Composite Risk"]],
                        ),
                        hoverinfo="skip",
                        name="Risk Hotspots",
                        showlegend=True,
                    )
                )
                fig_poly.add_trace(
                    go.Scattermap(
                        lat=hot_df["lat"].tolist(),
                        lon=hot_df["lon"].tolist(),
                        mode="markers",
                        marker=dict(
                            size=8,
                            color=["#ef4444" if r == "Critical" else "#fb923c" for r in hot_df["Composite Risk"]],
                        ),
                        hoverinfo="skip",
                        showlegend=False,
                    )
                )

        # ── Effect 3: Searched Area Highlight Polygon & Direct Callout Marker ──
        if focus_type != "all":
            focus_nos = set(focus_df["prabhagNo"].tolist())
            focus_geojson = {
                "type": "FeatureCollection",
                "features": [
                    f for f in geojson_data.get("features", [])
                    if int(f.get("properties", {}).get("prabhagNo", -1)) in focus_nos
                ],
            }
            fig_poly.add_trace(
                go.Choroplethmap(
                    geojson=focus_geojson,
                    locations=focus_df["prabhagNo"].tolist(),
                    z=[1] * len(focus_df),
                    featureidkey="properties.prabhagNo",
                    colorscale=[[0, "rgba(45,212,191,0.32)"], [1, "rgba(45,212,191,0.32)"]],
                    showscale=False,
                    marker_line_width=3.5,
                    marker_line_color="#2dd4bf",
                    hoverinfo="skip",
                    name="Searched Area",
                )
            )
            fig_poly.add_trace(
                go.Scattermap(
                    lat=focus_df["lat"].tolist(),
                    lon=focus_df["lon"].tolist(),
                    mode="markers+text",
                    marker=dict(size=16, color="#2dd4bf"),
                    text=[
                        f"📍 {r['Prabhag']} ({r['Temperature (°C)']:.1f}°C · {r['Composite Risk']})"
                        for _, r in focus_df.iterrows()
                    ],
                    textposition="top center",
                    textfont=dict(size=12, color="#2dd4bf" if is_dark else "#0f766e"),
                    hoverinfo="skip",
                    showlegend=False,
                )
            )

        # ── Ward (Prabhag) Centroid Labels ───────────────────────────────────
        if show_ward_labels:
            fig_poly.add_trace(
                go.Scattermap(
                    lat=view_p_df["lat"].tolist(),
                    lon=view_p_df["lon"].tolist(),
                    mode="text",
                    text=[f"P{int(n):02d}" for n in view_p_df["prabhagNo"]],
                    textfont=dict(size=10, color="#ffffff" if is_dark else "#0f172a"),
                    hoverinfo="skip",
                    showlegend=False,
                )
            )

        # ── Zone Centroid Labels ─────────────────────────────────────────────
        if show_zone_labels and zone_boundaries:
            zl_lats, zl_lons, zl_text = [], [], []
            for z_no in active_zone_nos:
                zb = zone_boundaries.get(z_no)
                if zb:
                    zl_lats.append(zb["centroid_lat"])
                    zl_lons.append(zb["centroid_lon"])
                    zl_text.append(f"Z{z_no} · {zb['zoneName']}")
            fig_poly.add_trace(
                go.Scattermap(
                    lat=zl_lats, lon=zl_lons, mode="text",
                    text=zl_text,
                    textfont=dict(size=12, color="#fde047" if is_dark else "#7f1d1d"),
                    hoverinfo="skip", showlegend=False,
                )
            )

        fig_poly.update_layout(
            margin=dict(l=0, r=0, t=0, b=0),
            height=650,
            map_style=basemap_choice,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=0.01,
                xanchor="left",
                x=0.01,
                bgcolor="rgba(10,20,35,0.78)" if is_dark else "rgba(255,255,255,0.88)",
            ),
        )
        st.plotly_chart(
            fig_poly,
            width="stretch",
            alt="Full-width interactive 38-Prabhag NMC boundary and 10-Zone perimeter climate risk map",
        )

# ══════════════════════════════════════════════════════════════════════════════
# MODE 2: FULL-WIDTH WARD POINT MAP WITH AREA SEARCH
# ══════════════════════════════════════════════════════════════════════════════
elif map_mode == "Ward Point Map":
    with st.container(border=True):
        c_search, c_layer = st.columns([1.2, 1.5], gap="small", vertical_alignment="bottom")
        with c_search:
            ward_search = st.selectbox(
                "Search & focus ward",
                options=["All Wards"] + view_wards_df["Ward"].tolist(),
                index=0,
                key="point_map_area_search",
            )
        with c_layer:
            layer_choice = st.segmented_control(
                "Map metric layer",
                ["Temperature (°C)", "5D Rain (mm)", "Composite Risk"],
                default="Temperature (°C)",
                label_visibility="collapsed",
            ) or "Temperature (°C)"

        focus_pts = view_wards_df if ward_search == "All Wards" else view_wards_df[view_wards_df["Ward"] == ward_search]
        if focus_pts.empty:
            focus_pts = view_wards_df

        map_func = getattr(px, "scatter_map", getattr(px, "scatter_mapbox", None))
        center_lat = float(focus_pts["lat"].mean())
        center_lon = float(focus_pts["lon"].mean())
        zoom_lvl = 13.4 if ward_search != "All Wards" else (11.5 if sel_zone == "All Nagpur (City Core)" else 12.6)

        fig_map = map_func(
            view_wards_df,
            lat="lat",
            lon="lon",
            hover_name="Ward",
            hover_data=["Zone", "Land Use", "Temperature (°C)", "5D Rain (mm)", "Drainage Risk", "Composite Risk"],
            color=layer_choice,
            size="Marker Size",
            color_continuous_scale="Turbo" if layer_choice != "5D Rain (mm)" else "Blues",
            size_max=24,
            zoom=zoom_lvl,
            center={"lat": center_lat, "lon": center_lon},
        )
        if ward_search != "All Wards":
            r0 = focus_pts.iloc[0]
            fig_map.add_trace(
                go.Scattermap(
                    lat=[r0["lat"]], lon=[r0["lon"]],
                    mode="markers+text",
                    marker=dict(size=20, color="#2dd4bf"),
                    text=[f"📍 {r0['Ward']} ({r0['Temperature (°C)']:.1f}°C · {r0['Composite Risk']})"],
                    textposition="top center",
                    textfont=dict(size=12, color="#2dd4bf"),
                    hoverinfo="skip", showlegend=False,
                )
            )
        fig_map.update_layout(margin=dict(l=0, r=0, t=0, b=0), height=640, map_style="carto-darkmatter")
        st.plotly_chart(
            fig_map,
            width="stretch",
            alt="Full-width interactive ward-level Nagpur climate risk point map",
        )

# ══════════════════════════════════════════════════════════════════════════════
# MODE 3: LIVE WEATHER RADAR & SATELLITE
# ══════════════════════════════════════════════════════════════════════════════
else:
    with st.container(border=True):
        overlay_choice = st.segmented_control(
            "Satellite & radar overlay",
            ["radar", "satellite", "rain", "wind", "temp"],
            default="radar",
            format_func=lambda x: {
                "radar": "Weather Radar",
                "satellite": "Satellite Imagery",
                "rain": "Precipitation",
                "wind": "Wind Streams",
                "temp": "Temperature",
            }[x],
        ) or "radar"

        lat, lon = sel_loc["lat"], sel_loc["lon"]
        windy_url = (
            f"https://embed.windy.com/embed2.html?lat={lat:.3f}&lon={lon:.3f}"
            f"&detailLat={lat:.3f}&detailLon={lon:.3f}&width=1200&height=620&zoom=8"
            f"&level=surface&overlay={overlay_choice}&product=ecmwf&menu=&message=true"
            f"&marker=true&calendar=now&pressure=true&type=map&location=coordinates"
            f"&detail=&metricWind=km%2Fh&metricTemp=%C2%B0C&radarRange=-1"
        )
        st.iframe(windy_url, height=620, alt=f"Live weather radar and satellite imagery centered on {sel_ward}")
