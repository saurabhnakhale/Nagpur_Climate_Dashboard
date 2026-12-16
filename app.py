import time
from datetime import datetime, timedelta
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

from climate_core import (
    IST,
    NAGPUR_ZONES_WARDS,
    load_active_location_feeds,
    render_live_status_strip,
    resolve_weather_header_theme,
)
from theme_system import apply_module_theme, load_logo_base64

# ── Global Dark Navy Plotly Theme ─────────────────────────────────────────────
pio.templates["nagpur_command"] = go.layout.Template(
    layout=go.Layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(11,30,53,0.35)",
        font=dict(family="Inter, Poppins, system-ui, sans-serif", color="#F8FAFC", size=12),
        colorway=["#00D4FF", "#14B8A6", "#3B82F6", "#F59E0B", "#EF4444", "#8B5CF6"],
        xaxis=dict(gridcolor="rgba(148,163,184,0.12)", zerolinecolor="rgba(148,163,184,0.18)", tickfont=dict(color="#94A3B8")),
        yaxis=dict(gridcolor="rgba(148,163,184,0.12)", zerolinecolor="rgba(148,163,184,0.18)", tickfont=dict(color="#94A3B8")),
        legend=dict(font=dict(color="#94A3B8", size=11), bgcolor="rgba(0,0,0,0)"),
    )
)
pio.templates.default = "nagpur_command"

st.set_page_config(
    page_title="Nagpur Weather Live 24/7 – AQI & Climate Dashboard",
    page_icon=":material/partly_cloudy_day:",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Initialize session state ──────────────────────────────────────────────────
today_ist = datetime.now(IST).date()
if "selected_zone" not in st.session_state:
    st.session_state["selected_zone"] = "All Nagpur (City Core)"
if "selected_ward" not in st.session_state:
    st.session_state["selected_ward"] = "All Wards (Central Observatory)"
if "time_range" not in st.session_state:
    st.session_state["time_range"] = "7 Days"
if "custom_dates" not in st.session_state:
    st.session_state["custom_dates"] = (today_ist - timedelta(days=14), today_ist - timedelta(days=1))
if "auto_refresh_sec" not in st.session_state:
    st.session_state["auto_refresh_sec"] = 300
if "last_fetch_epoch" not in st.session_state:
    st.session_state["last_fetch_epoch"] = time.time()
if "feed_live" not in st.session_state:
    st.session_state["feed_live"] = True

# ── Organized Sidebar Navigation (Logical Categories) ─────────────────────────
page = st.navigation(
    {
        "Command & Overview": [
            st.Page(
                "app_pages/executive_overview.py",
                title="Executive Climate Overview",
                icon=":material/dashboard:",
                default=True,
                help="Command center summary across temperature, AQI, heat, flood, vector risk, and advisories.",
            ),
        ],
        "Monitoring & Hazards": [
            st.Page(
                "app_pages/live_weather.py",
                title="Live Weather Monitoring",
                icon=":material/partly_cloudy_day:",
                help="Hourly & 7-day forecast, UV index, dew point, sunrise/sunset, wind rose, and threshold gauges.",
            ),
            st.Page(
                "app_pages/heat_impact.py",
                title="Heat Impact Analysis",
                icon=":material/thermostat:",
                help="Daily min/max, historical temperature deviation, UV exposure, and IMD Vidarbha heatwave alerts.",
            ),
            st.Page(
                "app_pages/rainfall_flood.py",
                title="Rainfall & Flood Impact",
                icon=":material/water_drop:",
                help="Rainfall probability, hourly/daily accumulation, historical rain, and waterlogging indicators.",
            ),
            st.Page(
                "app_pages/vector_disease.py",
                title="Vector-Borne Disease Risk",
                icon=":material/coronavirus:",
                help="Environmental suitability index and zone-wise Dengue/Malaria/Chikungunya surveillance.",
            ),
            st.Page(
                "app_pages/water_safety.py",
                title="Water Safety & Water-Borne Disease Intelligence",
                icon=":material/water:",
                help="IDSP outbreaks, NMC ESR water quality, OCW infrastructure, OSM water/sanitation & Flood API.",
            ),
            st.Page(
                "app_pages/air_quality.py",
                title="Air Quality Monitoring",
                icon=":material/air:",
                help="Official CPCB NAQI (0–500), PM2.5, PM10, gaseous pollutants, and station comparison.",
            ),
        ],
        "GIS & Regional Intelligence": [
            st.Page(
                "app_pages/climate_risk_map.py",
                title="Climate Risk Map",
                icon=":material/map:",
                help="Interactive Folium GIS map with 38 Prabhags, 149 health facilities, VBD hotspots & radar.",
            ),
            st.Page(
                "app_pages/multi_scale.py",
                title="Maharashtra & All-India",
                icon=":material/public:",
                help="Synoptic climate benchmarking across Maharashtra and India metros.",
            ),
        ],
        "Warning, History & Reports": [
            st.Page(
                "app_pages/early_warning.py",
                title="Early Warning & Advisories",
                icon=":material/notifications_active:",
                help="Centralized hazard alerts, official government references, and preventive health advisories.",
            ),
            st.Page(
                "app_pages/historical_analytics.py",
                title="Historical Climate Analytics",
                icon=":material/history:",
                help="Year, season & month climate archive trends and seasonal climate risk calendar.",
            ),
            st.Page(
                "app_pages/reports_centre.py",
                title="Reports & Data Centre",
                icon=":material/summarize:",
                help="Daily/Weekly/Monthly reports, PDF/Excel/CSV exports, and live API reliability status.",
            ),
        ],
    },
    position="sidebar",
)

# ── Sidebar: compact single-frame location, time-range & auto-refresh ─────────
with st.sidebar:
    st.caption("**LOCATION & FILTERS**")

    zone_list = list(NAGPUR_ZONES_WARDS.keys())
    selected_zone = st.selectbox(
        "NMC Zone",
        zone_list,
        index=zone_list.index(st.session_state["selected_zone"])
        if st.session_state["selected_zone"] in zone_list
        else 0,
        label_visibility="collapsed",
        key="zone_selector_widget",
    )
    st.session_state["selected_zone"] = selected_zone

    ward_list = list(NAGPUR_ZONES_WARDS[selected_zone].keys())
    current_ward = st.session_state["selected_ward"]
    ward_idx = ward_list.index(current_ward) if current_ward in ward_list else 0
    selected_ward = st.selectbox(
        "Ward / Station",
        ward_list,
        index=ward_idx,
        label_visibility="collapsed",
        key="ward_selector_widget",
    )
    st.session_state["selected_ward"] = selected_ward

    time_options = ["24 Hours", "7 Days", "30 Days", "1 Year", "Custom Date Range"]
    selected_tr = st.selectbox(
        "Analysis window",
        time_options,
        index=time_options.index(st.session_state["time_range"])
        if st.session_state["time_range"] in time_options
        else 1,
        label_visibility="collapsed",
        key="time_range_widget",
    )
    st.session_state["time_range"] = selected_tr

    if selected_tr == "Custom Date Range":
        custom_val = st.date_input(
            "Select date range",
            value=st.session_state["custom_dates"],
            min_value=today_ist - timedelta(days=730),
            max_value=today_ist - timedelta(days=1),
            label_visibility="collapsed",
            key="custom_dates_widget",
        )
        if isinstance(custom_val, (list, tuple)) and len(custom_val) == 2:
            st.session_state["custom_dates"] = custom_val

    refresh_map = {"Off": 0, "1m": 60, "5m": 300, "10m": 600}
    rev_map = {v: k for k, v in refresh_map.items()}
    choice = st.segmented_control(
        "Auto-refresh",
        list(refresh_map.keys()),
        default=rev_map.get(st.session_state["auto_refresh_sec"], "5m"),
        label_visibility="collapsed",
    ) or "5m"
    st.session_state["auto_refresh_sec"] = refresh_map[choice]

# ── Dynamic Module Theme & Weather-Responsive Cinematic Header ────────────────
_, _, _, _hdr_weather, _, _, _, _hdr_ts = load_active_location_feeds()
_mod_theme = apply_module_theme(page.title, _hdr_weather)
_w_theme = resolve_weather_header_theme(_hdr_weather)
_mod_accent = _mod_theme["accent"]
_now_ist_str = datetime.now(IST).strftime("%d %b %Y · %I:%M %p IST")
_last_upd_str = datetime.fromtimestamp(_hdr_ts, IST).strftime("%I:%M %p IST") if _hdr_ts else _now_ist_str
_is_live_hdr = bool(_hdr_weather)
_status_dot = "#10B981" if _is_live_hdr else "#EF4444"
_status_txt = "LIVE MONITORING" if _is_live_hdr else "FEED SYNCING"

_logo_uri = load_logo_base64()
_logo_html = (
    f'<img src="{_logo_uri}" alt="Nagpur Climate 360 Logo" style="height:60px; width:auto; object-fit:contain; flex-shrink:0; filter:drop-shadow(0 4px 12px rgba(0,212,255,0.22));" />'
    if _logo_uri
    else f"""<div style="width:48px; height:48px; border-radius:14px; flex-shrink:0; display:flex; align-items:center; justify-content:center; background:rgba(18,38,61,0.78); border:1px solid {_mod_accent};">
          <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="{_mod_accent}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M12 2v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="M20 12h2"/><path d="m19.07 4.93-1.41 1.41"/>
            <path d="M15.947 12.65a4 4 0 0 0-5.925-4.128"/>
            <path d="M13 22H7a5 5 0 1 1 4.9-6H13a3 3 0 0 1 0 6Z" stroke="#14B8A6"/>
          </svg></div>"""
)

st.html(
    f"""
    <div class="nc360-header" style="
        position:relative; overflow:hidden;
        display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:12px;
        padding:12px 20px; margin-bottom:8px; border-radius:16px;
        background: {_w_theme['texture']}, {_w_theme['bg']};
        border:1px solid {_mod_accent};
        box-shadow:0 12px 32px rgba(0,0,0,0.34), inset 0 1px 0 rgba(255,255,255,0.08);
    ">
      <div style="position:relative; z-index:1; display:flex; align-items:center; gap:14px; min-width:250px;">
        {_logo_html}
        <div>
          <div style="color:#F8FAFC; font-family:'Poppins','Inter',sans-serif; font-size:clamp(1.25rem,2.1vw,1.65rem); font-weight:800; line-height:1.15; letter-spacing:-0.02em;">
            Nagpur Climate 360
          </div>
          <div style="color:{_mod_accent}; font-size:clamp(0.78rem,1.05vw,0.92rem); font-weight:600; margin-top:2px;">
            Integrated Weather, Environment &amp; Public Health Intelligence Portal
          </div>
          <div style="color:#94A3B8; font-size:0.75rem; font-weight:500; margin-top:2px;">
            Real-Time Data. Smarter Decisions. Safer Nagpur.
          </div>
        </div>
      </div>

      <div class="nc360-right" style="position:relative; z-index:1; display:flex; flex-direction:column; align-items:flex-end; gap:6px;">
        <div style="display:flex; flex-wrap:wrap; gap:6px; justify-content:flex-end;">
          <span style="
              display:inline-flex; align-items:center; gap:6px;
              padding:4px 10px; border-radius:999px; font-size:0.72rem; font-weight:700;
              color:#F8FAFC; background:rgba(18,38,61,0.85); border:1px solid rgba(255,255,255,0.16);
          ">
            <span style="width:7px; height:7px; border-radius:50%; background:{_status_dot}; box-shadow:0 0 8px {_status_dot};"></span>
            {_status_txt}
          </span>
          <span style="
              display:inline-block; padding:4px 10px; border-radius:999px; font-size:0.72rem; font-weight:600;
              color:#F8FAFC; background:rgba(18,38,61,0.85); border:1px solid {_mod_accent};
          ">
            {_w_theme['label']}
          </span>
          <span style="
              display:inline-block; padding:4px 10px; border-radius:999px; font-size:0.72rem; font-weight:600;
              color:#F8FAFC; background:rgba(20,184,166,0.18); border:1px solid rgba(20,184,166,0.40);
          ">
            {page.title} · {_mod_theme['tagline_badge']}
          </span>
        </div>
        <div style="color:#94A3B8; font-size:0.73rem; font-weight:500;">
          {_now_ist_str} &nbsp;|&nbsp; Last Update: <strong style="color:#F8FAFC;">{_last_upd_str}</strong>
        </div>
      </div>
    </div>
    """
)

run_every = 1 if st.session_state["auto_refresh_sec"] > 0 else None


@st.fragment(run_every=run_every)
def _live_status_fragment():
    render_live_status_strip()


_live_status_fragment()

# ── Run active module page ────────────────────────────────────────────────────
page.run()
