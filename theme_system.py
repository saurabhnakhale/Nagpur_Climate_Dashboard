import base64
from pathlib import Path
from typing import Any

import streamlit as st

BG_DIR = Path(__file__).resolve().parent / "assets" / "backgrounds"

# ── Centralized Module Theme Configuration Dictionary ─────────────────────────
MODULE_THEMES: dict[str, dict[str, Any]] = {
    "Executive Climate Overview": {
        "accent": "#00D4FF",
        "secondary": "#14B8A6",
        "bg_file": "executive_overview.webp",
        "fallback_grad": "linear-gradient(155deg, #060D1B 0%, #0B1E35 55%, #060D1B 100%)",
        "overlay": "rgba(6, 13, 27, 0.42)",
        "card_bg": "rgba(12, 26, 46, 0.72)",
        "tagline_badge": "Command Centre",
    },
    "Live Weather Monitoring": {
        "accent": "#38BDF8",
        "secondary": "#0EA5E9",
        "bg_file": "weather.webp",
        "fallback_grad": "linear-gradient(155deg, #061326 0%, #0E345C 55%, #07142A 100%)",
        "overlay": "rgba(6, 15, 32, 0.38)",
        "card_bg": "rgba(11, 28, 52, 0.72)",
        "tagline_badge": "Atmospheric Telemetry",
    },
    "Heat Impact Analysis": {
        "accent": "#F59E0B",
        "secondary": "#EA580C",
        "bg_file": "heatwave.webp",
        "fallback_grad": "linear-gradient(155deg, #160C0A 0%, #30180C 55%, #100A0E 100%)",
        "overlay": "rgba(18, 10, 8, 0.42)",
        "card_bg": "rgba(32, 18, 12, 0.72)",
        "tagline_badge": "Thermal & UHI Stress",
    },
    "Rainfall & Flood Impact": {
        "accent": "#06B6D4",
        "secondary": "#0284C7",
        "bg_file": "rainfall.webp",
        "fallback_grad": "linear-gradient(155deg, #051020 0%, #082A44 55%, #050E1C 100%)",
        "overlay": "rgba(5, 14, 28, 0.40)",
        "card_bg": "rgba(9, 26, 46, 0.72)",
        "tagline_badge": "Monsoon & Hydrology",
    },
    "Vector-Borne Disease Risk": {
        "accent": "#34D399",
        "secondary": "#10B981",
        "bg_file": "vector_disease.webp",
        "fallback_grad": "linear-gradient(155deg, #051612 0%, #092C22 55%, #051012 100%)",
        "overlay": "rgba(5, 18, 14, 0.42)",
        "card_bg": "rgba(9, 28, 22, 0.72)",
        "tagline_badge": "Epidemiology & VBD",
    },
    "Air Quality Monitoring": {
        "accent": "#A5B4FC",
        "secondary": "#6366F1",
        "bg_file": "air_quality.webp",
        "fallback_grad": "linear-gradient(155deg, #0D1220 0%, #1A243A 55%, #0B101C 100%)",
        "overlay": "rgba(11, 16, 28, 0.40)",
        "card_bg": "rgba(18, 26, 44, 0.74)",
        "tagline_badge": "CPCB NAQI & Particulates",
    },
    "Climate Risk Map": {
        "accent": "#818CF8",
        "secondary": "#6366F1",
        "bg_file": "gis_map.webp",
        "fallback_grad": "linear-gradient(155deg, #0A0C22 0%, #181840 55%, #080A1C 100%)",
        "overlay": "rgba(8, 10, 28, 0.42)",
        "card_bg": "rgba(14, 18, 44, 0.74)",
        "tagline_badge": "GIS Spatial Intelligence",
    },
    "Maharashtra & All-India": {
        "accent": "#2DD4BF",
        "secondary": "#0D9488",
        "bg_file": "india_maharashtra.webp",
        "fallback_grad": "linear-gradient(155deg, #06121C 0%, #0A2838 55%, #060E18 100%)",
        "overlay": "rgba(6, 16, 26, 0.40)",
        "card_bg": "rgba(10, 28, 42, 0.72)",
        "tagline_badge": "Multi-Scale Synoptic",
    },
    "Early Warning & Advisories": {
        "accent": "#FB7185",
        "secondary": "#E11D48",
        "bg_file": "heatwave.webp",
        "fallback_grad": "linear-gradient(155deg, #1B0B14 0%, #341122 55%, #0E0810 100%)",
        "overlay": "rgba(18, 8, 14, 0.46)",
        "card_bg": "rgba(34, 14, 24, 0.76)",
        "tagline_badge": "Early Warning System",
    },
    "Historical Climate Analytics": {
        "accent": "#60A5FA",
        "secondary": "#2563EB",
        "bg_file": "weather.webp",
        "fallback_grad": "linear-gradient(155deg, #071326 0%, #102848 55%, #060D1B 100%)",
        "overlay": "rgba(6, 14, 30, 0.44)",
        "card_bg": "rgba(12, 26, 48, 0.74)",
        "tagline_badge": "Archive & Seasonality",
    },
    "Reports & Data Centre": {
        "accent": "#38BDF8",
        "secondary": "#14B8A6",
        "bg_file": "reports_centre.webp",
        "fallback_grad": "linear-gradient(155deg, #060D1B 0%, #0B1E35 55%, #060D1B 100%)",
        "overlay": "rgba(6, 13, 27, 0.44)",
        "card_bg": "rgba(12, 26, 46, 0.76)",
        "tagline_badge": "Reports & Reliability",
    },
    "Water Safety & Water-Borne Disease Intelligence": {
        "accent": "#06B6D4",
        "secondary": "#0284C7",
        "bg_file": "water_safety.webp",
        "fallback_grad": "linear-gradient(155deg, #041224 0%, #092C4C 55%, #040E1C 100%)",
        "overlay": "rgba(4, 14, 28, 0.40)",
        "card_bg": "rgba(8, 28, 48, 0.74)",
        "tagline_badge": "Water & Epidemiology",
    },
}


def _hex_to_rgb(hex_str: str) -> str:
    h = hex_str.lstrip("#")
    return f"{int(h[0:2], 16)}, {int(h[2:4], 16)}, {int(h[4:6], 16)}"


def _weather_tint(current_w: dict | None, base_overlay: str) -> str:
    """Return a subtle weather-responsive tint (35–48% total dark overlay) without hiding the photo."""
    if not current_w:
        return base_overlay
    w_info = (current_w.get("weather") or [{}])[0]
    w_main = str(w_info.get("main", "")).lower()
    icon = str(w_info.get("icon", "01d"))
    if "thunder" in w_main or w_info.get("id", 800) in range(200, 300):
        return "rgba(18, 14, 46, 0.48)"
    if "rain" in w_main or "drizzle" in w_main:
        return "rgba(6, 20, 44, 0.46)"
    if icon.endswith("n"):
        return "rgba(4, 10, 26, 0.50)"
    if "cloud" in w_main or "mist" in w_main or "haze" in w_main:
        return "rgba(15, 25, 42, 0.44)"
    return "rgba(6, 18, 38, 0.36)"


@st.cache_data(ttl=86400, show_spinner=False)
def load_bg_base64(filename: str) -> str | None:
    """Load and cache an optimized WebP background image as a base64 data URI."""
    path = BG_DIR / filename
    if not path.exists():
        return None
    raw = path.read_bytes()
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:image/webp;base64,{b64}"


@st.cache_data(ttl=86400, show_spinner=False)
def load_logo_base64() -> str | None:
    """Load and cache the transparent Nagpur Climate 360 PNG logo as a base64 data URI."""
    path = Path(__file__).resolve().parent / "assets" / "nagpur_climate_360_logo.png"
    if not path.exists():
        return None
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def apply_module_theme(module_title: str, current_w: dict | None = None) -> dict[str, Any]:
    """Apply module-specific photographic WebP background, moderate overlay (35-50%), and adaptive accent."""
    cfg = dict(MODULE_THEMES.get(module_title, MODULE_THEMES["Executive Climate Overview"]))
    overlay = _weather_tint(current_w, cfg["overlay"]) if module_title == "Live Weather Monitoring" else cfg["overlay"]

    accent = cfg["accent"]
    accent_rgb = _hex_to_rgb(accent)
    bg_data_uri = load_bg_base64(cfg["bg_file"])

    if bg_data_uri:
        bg_css = (
            f"linear-gradient(180deg, {overlay} 0%, rgba(6, 13, 27, 0.48) 100%), "
            f"url('{bg_data_uri}')"
        )
    else:
        bg_css = cfg["fallback_grad"]

    st.html(
        f"""
        <style>
          @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Poppins:wght@600;700;800&display=swap');

          html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
          }}

          /* Full Main-Content Photographic Background */
          [data-testid="stAppViewContainer"] {{
            background-image: {bg_css} !important;
            background-size: cover !important;
            background-position: center center !important;
            background-repeat: no-repeat !important;
            background-attachment: fixed !important;
            color: #F8FAFC !important;
          }}

          /* Keep inner main wrapper transparent so photo shines through */
          [data-testid="stMain"], [data-testid="stAppViewBlockContainer"] {{
            background: transparent !important;
          }}

          [data-testid="stHeader"] {{
            background: rgba(6, 13, 27, 0.68) !important;
            backdrop-filter: blur(10px);
            border-bottom: 1px solid rgba({accent_rgb}, 0.25);
          }}

          /* Consistent Dark Navy Sidebar — Ultra-Compact Single-Frame Fit */
          [data-testid="stSidebar"] {{
            background: linear-gradient(180deg, rgba(8, 20, 38, 0.96) 0%, rgba(6, 13, 27, 0.98) 100%) !important;
            border-right: 1px solid rgba({accent_rgb}, 0.22) !important;
          }}
          [data-testid="stSidebarContent"] {{
            padding: 0.45rem 0.6rem 0.45rem !important;
          }}
          [data-testid="stSidebar"] [data-testid="stVerticalBlock"] {{
            gap: 0.28rem !important;
          }}
          [data-testid="stSidebarNav"] {{
            padding-top: 0.1rem !important;
            padding-bottom: 0.1rem !important;
          }}
          [data-testid="stSidebarNav"] ul {{
            padding-top: 0.1rem !important;
            padding-bottom: 0.1rem !important;
          }}
          [data-testid="stSidebarNav"] header,
          [data-testid="stNavSectionHeader"] {{
            padding: 0.28rem 0.45rem 0.08rem !important;
            font-size: 0.76rem !important;
            font-weight: 700 !important;
            letter-spacing: 0.05em;
            text-transform: uppercase;
            color: #94A3B8 !important;
          }}
          [data-testid="stSidebarNavLink"] {{
            border-radius: 8px !important;
            margin: 1px 4px !important;
            padding: 0.24rem 0.55rem !important;
            min-height: 1.85rem !important;
            font-size: 0.90rem !important;
            border: 1px solid transparent !important;
            transition: background 0.18s ease, border-color 0.18s ease !important;
          }}
          [data-testid="stSidebarNavLink"] span {{
            font-size: 0.90rem !important;
            font-weight: 500 !important;
            line-height: 1.22 !important;
          }}
          [data-testid="stSidebarNavLink"]:hover {{
            background: rgba({accent_rgb}, 0.14) !important;
            border-color: rgba({accent_rgb}, 0.30) !important;
          }}
          [data-testid="stSidebarNavLink"][aria-current="page"] {{
            background: linear-gradient(90deg, rgba({accent_rgb}, 0.26), rgba({accent_rgb}, 0.10)) !important;
            border: 1px solid rgba({accent_rgb}, 0.60) !important;
            box-shadow: 0 0 12px rgba({accent_rgb}, 0.18);
          }}
          [data-testid="stSidebar"] hr {{
            margin: 0.25rem 0 !important;
          }}
          [data-testid="stSidebar"] [data-baseweb="select"] > div {{
            min-height: 2.3rem !important;
            font-size: 0.92rem !important;
          }}
          [data-testid="stSidebar"] [data-baseweb="select"] span,
          [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p,
          [data-testid="stSidebar"] [data-testid="stSegmentedControl"] button {{
            font-size: 0.90rem !important;
          }}

          /* Glassmorphism KPI Cards — Compact Single-Screen Sizing */
          [data-testid="stMetric"] {{
            background: linear-gradient(145deg, {cfg['card_bg']}, rgba(6, 13, 27, 0.68)) !important;
            backdrop-filter: blur(12px);
            -webkit-backdrop-filter: blur(12px);
            border: 1px solid rgba({accent_rgb}, 0.28) !important;
            border-radius: 11px !important;
            padding: 7px 10px !important;
            min-height: 0 !important;
            box-shadow: 0 6px 18px rgba(0, 0, 0, 0.30), inset 0 1px 0 rgba(255, 255, 255, 0.08) !important;
            transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease !important;
          }}
          [data-testid="stMetric"]:hover {{
            transform: translateY(-2px);
            border-color: rgba({accent_rgb}, 0.65) !important;
            box-shadow: 0 10px 22px rgba({accent_rgb}, 0.18) !important;
          }}
          [data-testid="stMetricLabel"] {{
            color: #CBD5E1 !important;
            font-weight: 600 !important;
            font-size: 0.70rem !important;
            line-height: 1.1 !important;
          }}
          [data-testid="stMetricValue"] {{
            color: #F8FAFC !important;
            font-family: 'Poppins', 'Inter', sans-serif !important;
            font-weight: 700 !important;
            font-size: 1.25rem !important;
            line-height: 1.15 !important;
          }}
          [data-testid="stMetricDelta"] {{
            font-size: 0.68rem !important;
            line-height: 1.1 !important;
          }}

          /* Dark Translucent Chart & Table Containers */
          [data-testid="stSubheader"], h2, h3 {{
            color: #F8FAFC !important;
            border-left: 3px solid {accent};
            padding-left: 8px;
          }}
          [data-testid="stVerticalBlockBorderWrapper"] {{
            border-radius: 14px !important;
            border-color: rgba({accent_rgb}, 0.24) !important;
            background: rgba(6, 13, 27, 0.56) !important;
            backdrop-filter: blur(10px);
            -webkit-backdrop-filter: blur(10px);
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.28);
          }}

          /* Tabs */
          .stTabs [data-baseweb="tab-list"] {{
            gap: 6px;
            background: rgba(8, 20, 38, 0.74);
            padding: 4px;
            border-radius: 11px;
            border: 1px solid rgba({accent_rgb}, 0.22);
          }}
          .stTabs [data-baseweb="tab"] {{
            border-radius: 8px !important;
            color: #CBD5E1 !important;
            font-weight: 600 !important;
          }}
          .stTabs [aria-selected="true"] {{
            background: linear-gradient(90deg, rgba({accent_rgb}, 0.30), rgba({accent_rgb}, 0.14)) !important;
            color: #F8FAFC !important;
          }}

          @media (prefers-reduced-motion: reduce) {{
            *, *::before, *::after {{
              transition: none !important;
              animation: none !important;
            }}
          }}

          @media (max-width: 768px) {{
            .nc360-header {{ padding: 12px 14px !important; }}
            .nc360-right {{ align-items: flex-start !important; width: 100%; }}
          }}
        </style>
        """
    )
    return cfg
