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

# ── Command Centre Visual System (CSS + Glassmorphism + GIS Grid) ─────────────
st.html(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Poppins:wght@600;700;800&display=swap');

      html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
      }

      /* Deep Navy Gradient + Subtle GIS Geo Grid & Contour Overlay */
      [data-testid="stAppViewContainer"] {
        background:
          radial-gradient(circle at 14% 12%, rgba(0, 212, 255, 0.08), transparent 36%),
          radial-gradient(circle at 86% 82%, rgba(20, 184, 166, 0.08), transparent 38%),
          repeating-linear-gradient(0deg, rgba(148, 163, 184, 0.03) 0px, rgba(148, 163, 184, 0.03) 1px, transparent 1px, transparent 48px),
          repeating-linear-gradient(90deg, rgba(148, 163, 184, 0.03) 0px, rgba(148, 163, 184, 0.03) 1px, transparent 1px, transparent 48px),
          linear-gradient(155deg, #060D1B 0%, #0B1E35 55%, #060D1B 100%) !important;
        color: #F8FAFC !important;
      }

      [data-testid="stHeader"] {
        background: rgba(6, 13, 27, 0.78) !important;
        backdrop-filter: blur(12px);
        border-bottom: 1px solid rgba(0, 212, 255, 0.14);
      }

      /* Sidebar Redesign (#081426 + Cyan Active Highlight) */
      [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #081426 0%, #060D1B 100%) !important;
        border-right: 1px solid rgba(0, 212, 255, 0.16) !important;
      }
      [data-testid="stSidebarNavLink"] {
        border-radius: 10px !important;
        margin: 2px 6px !important;
        transition: background 0.18s ease, border-color 0.18s ease, transform 0.18s ease !important;
        border: 1px solid transparent !important;
      }
      [data-testid="stSidebarNavLink"]:hover {
        background: rgba(0, 212, 255, 0.10) !important;
        border-color: rgba(0, 212, 255, 0.25) !important;
      }
      [data-testid="stSidebarNavLink"][aria-current="page"] {
        background: linear-gradient(90deg, rgba(0, 212, 255, 0.20), rgba(20, 184, 166, 0.12)) !important;
        border: 1px solid rgba(0, 212, 255, 0.45) !important;
        box-shadow: 0 0 14px rgba(0, 212, 255, 0.15);
      }

      /* Glassmorphism KPI Cards (#12263D) */
      [data-testid="stMetric"] {
        background: linear-gradient(145deg, rgba(18, 38, 61, 0.86), rgba(11, 30, 53, 0.82)) !important;
        backdrop-filter: blur(10px);
        -webkit-backdrop-filter: blur(10px);
        border: 1px solid rgba(0, 212, 255, 0.20) !important;
        border-radius: 14px !important;
        padding: 12px 14px !important;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.28), inset 0 1px 0 rgba(255, 255, 255, 0.05) !important;
        transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease !important;
      }
      [data-testid="stMetric"]:hover {
        transform: translateY(-2px);
        border-color: rgba(0, 212, 255, 0.48) !important;
        box-shadow: 0 12px 28px rgba(0, 212, 255, 0.12) !important;
      }
      [data-testid="stMetricLabel"] {
        color: #94A3B8 !important;
        font-weight: 600 !important;
        font-size: 0.76rem !important;
        letter-spacing: 0.02em;
      }
      [data-testid="stMetricValue"] {
        color: #F8FAFC !important;
        font-family: 'Poppins', 'Inter', sans-serif !important;
        font-weight: 700 !important;
      }

      /* Containers & Tabs */
      [data-testid="stVerticalBlockBorderWrapper"] {
        border-radius: 14px !important;
        border-color: rgba(148, 163, 184, 0.16) !important;
      }
      .stTabs [data-baseweb="tab-list"] {
        gap: 6px;
        background: rgba(11, 30, 53, 0.65);
        padding: 4px;
        border-radius: 11px;
        border: 1px solid rgba(0, 212, 255, 0.15);
      }
      .stTabs [data-baseweb="tab"] {
        border-radius: 8px !important;
        color: #94A3B8 !important;
        font-weight: 600 !important;
      }
      .stTabs [aria-selected="true"] {
        background: linear-gradient(90deg, rgba(0, 212, 255, 0.22), rgba(20, 184, 166, 0.18)) !important;
        color: #F8FAFC !important;
      }

      /* Reduced Motion Support */
      @media (prefers-reduced-motion: reduce) {
        *, *::before, *::after {
          transition: none !important;
          animation: none !important;
        }
      }

      /* Mobile / Tablet Responsiveness */
      @media (max-width: 768px) {
        .nc360-header {
          padding: 12px 14px !important;
        }
        .nc360-right {
          align-items: flex-start !important;
          width: 100%;
        }
      }
    </style>
    """
)

# ── Dynamic Weather-Responsive Cinematic Header ───────────────────────────────
_, _, _, _hdr_weather, _, _, _, _hdr_ts = load_active_location_feeds()
_w_theme = resolve_weather_header_theme(_hdr_weather)
_now_ist_str = datetime.now(IST).strftime("%d %b %Y · %I:%M %p IST")
_last_upd_str = datetime.fromtimestamp(_hdr_ts, IST).strftime("%I:%M %p IST") if _hdr_ts else _now_ist_str
_is_live_hdr = bool(_hdr_weather)
_status_dot = "#10B981" if _is_live_hdr else "#EF4444"
_status_txt = "LIVE MONITORING" if _is_live_hdr else "FEED SYNCING"

st.html(
    f"""
    <div class="nc360-header" style="
        position:relative; overflow:hidden;
        display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:12px;
        padding:14px 20px; margin-bottom:8px; border-radius:16px;
        background: {_w_theme['texture']}, {_w_theme['bg']};
        border:1px solid {_w_theme['glow']};
        box-shadow:0 12px 32px rgba(0,0,0,0.34), inset 0 1px 0 rgba(255,255,255,0.08);
    ">
      <div style="position:relative; z-index:1; display:flex; align-items:center; gap:14px; min-width:250px;">
        <div style="
            width:48px; height:48px; border-radius:14px; flex-shrink:0;
            display:flex; align-items:center; justify-content:center;
            background:rgba(18,38,61,0.75);
            border:1px solid {_w_theme['accent']};
            box-shadow:0 0 16px {_w_theme['glow']};
        ">
          <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="{_w_theme['accent']}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M12 2v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="M20 12h2"/><path d="m19.07 4.93-1.41 1.41"/>
            <path d="M15.947 12.65a4 4 0 0 0-5.925-4.128"/>
            <path d="M13 22H7a5 5 0 1 1 4.9-6H13a3 3 0 0 1 0 6Z" stroke="#14B8A6"/>
          </svg>
        </div>
        <div>
          <div style="color:#F8FAFC; font-family:'Poppins','Inter',sans-serif; font-size:clamp(1.25rem,2.1vw,1.65rem); font-weight:800; line-height:1.15; letter-spacing:-0.02em;">
            Nagpur Climate 360
          </div>
          <div style="color:#00D4FF; font-size:clamp(0.78rem,1.05vw,0.92rem); font-weight:600; margin-top:2px;">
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
              color:#F8FAFC; background:rgba(0,212,255,0.16); border:1px solid rgba(0,212,255,0.38);
          ">
            {_w_theme['label']}
          </span>
          <span style="
              display:inline-block; padding:4px 10px; border-radius:999px; font-size:0.72rem; font-weight:600;
              color:#5EEAD4; background:rgba(20,184,166,0.15); border:1px solid rgba(20,184,166,0.35);
          ">
            {page.title}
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
