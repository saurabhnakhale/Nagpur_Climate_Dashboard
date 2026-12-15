import time
from datetime import datetime, timedelta
import streamlit as st

from climate_core import (
    IST,
    NAGPUR_ZONES_WARDS,
    render_live_status_strip,
)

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

# ── Professional navigation menu with Material icons ──────────────────────────
page = st.navigation(
    {
        "Nagpur Urban Modules": [
            st.Page(
                "app_pages/executive_overview.py",
                title="Executive Climate Overview",
                icon=":material/dashboard:",
                default=True,
                help="Command center summary across temperature, AQI, heat, flood, vector risk, and integrated scores.",
            ),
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
                help="Environmental suitability index and Dengue/Malaria surveillance.",
            ),
            st.Page(
                "app_pages/air_quality.py",
                title="Air Quality Monitoring",
                icon=":material/air:",
                help="Official CPCB NAQI (0–500), PM2.5, PM10, and gaseous pollutants.",
            ),
            st.Page(
                "app_pages/climate_risk_map.py",
                title="Climate Risk Map",
                icon=":material/map:",
                help="Zone-wise risk map and live weather radar & satellite tracking.",
            ),
        ],
        "Regional & National": [
            st.Page(
                "app_pages/multi_scale.py",
                title="Maharashtra & All-India",
                icon=":material/public:",
                help="Synoptic climate benchmarking across Maharashtra and India metros.",
            ),
        ],
    },
    position="sidebar",
)

# ── Sidebar: location selector, dynamic time-range filter, auto-refresh ───────
with st.sidebar:
    st.divider()
    st.markdown("**Location scope**")

    zone_list = list(NAGPUR_ZONES_WARDS.keys())
    selected_zone = st.selectbox(
        "NMC Zone",
        zone_list,
        index=zone_list.index(st.session_state["selected_zone"])
        if st.session_state["selected_zone"] in zone_list
        else 0,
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
        key="ward_selector_widget",
    )
    st.session_state["selected_ward"] = selected_ward

    st.divider()
    st.markdown("**Time range**")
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
            key="custom_dates_widget",
        )
        if isinstance(custom_val, (list, tuple)) and len(custom_val) == 2:
            st.session_state["custom_dates"] = custom_val

    st.divider()
    st.markdown("**Auto-refresh**")
    refresh_map = {"Off": 0, "1m": 60, "5m": 300, "10m": 600}
    rev_map = {v: k for k, v in refresh_map.items()}
    choice = st.segmented_control(
        "Refresh interval",
        list(refresh_map.keys()),
        default=rev_map.get(st.session_state["auto_refresh_sec"], "5m"),
        label_visibility="collapsed",
    ) or "5m"
    st.session_state["auto_refresh_sec"] = refresh_map[choice]

# ── Compact branded header + live status / freshness / countdown fragment ──────
st.html(
    f"""
    <div style="
        display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:12px;
        padding:12px 18px; margin-bottom:8px; border-radius:14px;
        background:linear-gradient(115deg,#071324 0%,#0c1f38 58%,#102a49 100%);
        border:1px solid rgba(45,212,191,0.28);
        box-shadow:0 8px 24px rgba(0,0,0,0.25);
    ">
      <div style="display:flex; align-items:center; gap:13px; min-width:240px;">
        <div style="
            width:44px; height:44px; border-radius:12px; flex-shrink:0;
            display:flex; align-items:center; justify-content:center;
            background:linear-gradient(135deg,rgba(45,212,191,0.18),rgba(59,130,246,0.22));
            border:1px solid rgba(45,212,191,0.40);
        ">
          <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#2dd4bf" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M12 2v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="M20 12h2"/><path d="m19.07 4.93-1.41 1.41"/>
            <path d="M15.947 12.65a4 4 0 0 0-5.925-4.128"/>
            <path d="M13 22H7a5 5 0 1 1 4.9-6H13a3 3 0 0 1 0 6Z" stroke="#60a5fa"/>
          </svg>
        </div>
        <div>
          <div style="color:#ffffff; font-size:clamp(1.25rem,2vw,1.6rem); font-weight:800; line-height:1.15; letter-spacing:-0.02em;">
            Nagpur Climate 360
          </div>
          <div style="color:#2dd4bf; font-size:clamp(0.78rem,1.05vw,0.92rem); font-weight:600; margin-top:2px;">
            Integrated Weather, Environment &amp; Public Health Intelligence Portal
          </div>
        </div>
      </div>
      <div style="display:flex; flex-direction:column; align-items:flex-end; gap:4px;">
        <span style="
            display:inline-block; padding:4px 11px; border-radius:999px; font-size:0.74rem; font-weight:600;
            color:#e2f1ff; background:rgba(59,130,246,0.16); border:1px solid rgba(96,165,250,0.32);
        ">
          Active Module: {page.title}
        </span>
        <span style="color:#94a3b8; font-size:0.76rem; font-weight:500; letter-spacing:0.01em;">
          Real-Time Data. Smarter Decisions. Safer Nagpur.
        </span>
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
