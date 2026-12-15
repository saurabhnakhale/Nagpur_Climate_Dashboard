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
        "overlay": "rgba(6, 13, 27, 0.56)",
        "card_bg": "rgba(18, 38, 61, 0.84)",
        "tagline_badge": "Command Centre",
    },
    "Live Weather Monitoring": {
        "accent": "#38BDF8",
        "secondary": "#0EA5E9",
        "bg_file": "weather_sunny.webp",
        "fallback_grad": "linear-gradient(155deg, #061326 0%, #0E345C 55%, #07142A 100%)",
        "overlay": "rgba(6, 15, 32, 0.52)",
        "card_bg": "rgba(14, 34, 62, 0.84)",
        "tagline_badge": "Atmospheric Telemetry",
    },
    "Heat Impact Analysis": {
        "accent": "#F59E0B",
        "secondary": "#EA580C",
        "bg_file": "heat_impact.webp",
        "fallback_grad": "linear-gradient(155deg, #160C0A 0%, #30180C 55%, #100A0E 100%)",
        "overlay": "rgba(18, 10, 8, 0.56)",
        "card_bg": "rgba(38, 22, 14, 0.84)",
        "tagline_badge": "Thermal & UHI Stress",
    },
    "Rainfall & Flood Impact": {
        "accent": "#06B6D4",
        "secondary": "#0284C7",
        "bg_file": "rainfall_flood.webp",
        "fallback_grad": "linear-gradient(155deg, #051020 0%, #082A44 55%, #050E1C 100%)",
        "overlay": "rgba(5, 14, 28, 0.54)",
        "card_bg": "rgba(10, 32, 54, 0.84)",
        "tagline_badge": "Monsoon & Hydrology",
    },
    "Vector-Borne Disease Risk": {
        "accent": "#34D399",
        "secondary": "#10B981",
        "bg_file": "vector_disease.webp",
        "fallback_grad": "linear-gradient(155deg, #051612 0%, #092C22 55%, #051012 100%)",
        "overlay": "rgba(5, 18, 14, 0.56)",
        "card_bg": "rgba(10, 34, 28, 0.84)",
        "tagline_badge": "Epidemiology & VBD",
    },
    "Air Quality Monitoring": {
        "accent": "#A5B4FC",
        "secondary": "#6366F1",
        "bg_file": "air_quality.webp",
        "fallback_grad": "linear-gradient(155deg, #0D1220 0%, #1A243A 55%, #0B101C 100%)",
        "overlay": "rgba(11, 16, 28, 0.56)",
        "card_bg": "rgba(22, 30, 48, 0.85)",
        "tagline_badge": "CPCB NAQI & Particulates",
    },
    "Climate Risk Map": {
        "accent": "#818CF8",
        "secondary": "#6366F1",
        "bg_file": "climate_risk_map.webp",
        "fallback_grad": "linear-gradient(155deg, #0A0C22 0%, #181840 55%, #080A1C 100%)",
        "overlay": "rgba(8, 10, 28, 0.56)",
        "card_bg": "rgba(18, 22, 52, 0.85)",
        "tagline_badge": "GIS Spatial Intelligence",
    },
    "Maharashtra & All-India": {
        "accent": "#2DD4BF",
        "secondary": "#0D9488",
        "bg_file": "multi_scale.webp",
        "fallback_grad": "linear-gradient(155deg, #06121C 0%, #0A2838 55%, #060E18 100%)",
        "overlay": "rgba(6, 16, 26, 0.55)",
        "card_bg": "rgba(12, 34, 48, 0.84)",
        "tagline_badge": "Multi-Scale Synoptic",
    },
}


def _hex_to_rgb(hex_str: str) -> str:
    h = hex_str.lstrip("#")
    return f"{int(h[0:2], 16)}, {int(h[2:4], 16)}, {int(h[4:6], 16)}"


def _resolve_weather_bg_file(current_w: dict | None) -> str:
    if not current_w:
        return "weather_sunny.webp"
    w_info = (current_w.get("weather") or [{}])[0]
    w_main = str(w_info.get("main", "")).lower()
    icon = str(w_info.get("icon", "01d"))
    if "thunder" in w_main or w_info.get("id", 800) in range(200, 300):
        return "weather_thunderstorm.webp"
    if "rain" in w_main or "drizzle" in w_main:
        return "weather_rainy.webp"
    if icon.endswith("n"):
        return "weather_night.webp"
    if "cloud" in w_main or "mist" in w_main or "haze" in w_main or "fog" in w_main:
        return "weather_cloudy.webp"
    return "weather_sunny.webp"


@st.cache_data(ttl=86400, show_spinner=False)
def load_bg_base64(filename: str) -> str | None:
    """Load and cache an optimized WebP background image as a base64 data URI."""
    path = BG_DIR / filename
    if not path.exists():
        return None
    raw = path.read_bytes()
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:image/webp;base64,{b64}"


def apply_module_theme(module_title: str, current_w: dict | None = None) -> dict[str, Any]:
    """Apply module-specific WebP background, dark overlay, and adaptive accent styling."""
    cfg = dict(MODULE_THEMES.get(module_title, MODULE_THEMES["Executive Climate Overview"]))
    if module_title == "Live Weather Monitoring":
        cfg["bg_file"] = _resolve_weather_bg_file(current_w)

    accent = cfg["accent"]
    accent_rgb = _hex_to_rgb(accent)
    bg_data_uri = load_bg_base64(cfg["bg_file"])

    if bg_data_uri:
        bg_css = (
            f"linear-gradient(180deg, {cfg['overlay']}, rgba(6, 13, 27, 0.78)), "
            f"url('{bg_data_uri}') center / cover no-repeat fixed"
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

          [data-testid="stAppViewContainer"] {{
            background: {bg_css} !important;
            color: #F8FAFC !important;
            transition: background 0.35s ease;
          }}

          [data-testid="stHeader"] {{
            background: rgba(6, 13, 27, 0.78) !important;
            backdrop-filter: blur(12px);
            border-bottom: 1px solid rgba({accent_rgb}, 0.22);
          }}

          /* Consistent Dark Sidebar with Module Accent Highlight */
          [data-testid="stSidebar"] {{
            background: linear-gradient(180deg, #081426 0%, #060D1B 100%) !important;
            border-right: 1px solid rgba({accent_rgb}, 0.20) !important;
          }}
          [data-testid="stSidebarNavLink"] {{
            border-radius: 10px !important;
            margin: 2px 6px !important;
            border: 1px solid transparent !important;
            transition: background 0.18s ease, border-color 0.18s ease !important;
          }}
          [data-testid="stSidebarNavLink"]:hover {{
            background: rgba({accent_rgb}, 0.12) !important;
            border-color: rgba({accent_rgb}, 0.28) !important;
          }}
          [data-testid="stSidebarNavLink"][aria-current="page"] {{
            background: linear-gradient(90deg, rgba({accent_rgb}, 0.24), rgba({accent_rgb}, 0.08)) !important;
            border: 1px solid rgba({accent_rgb}, 0.55) !important;
            box-shadow: 0 0 14px rgba({accent_rgb}, 0.18);
          }}

          /* Glassmorphism KPI Cards */
          [data-testid="stMetric"] {{
            background: linear-gradient(145deg, {cfg['card_bg']}, rgba(6, 13, 27, 0.84)) !important;
            backdrop-filter: blur(10px);
            -webkit-backdrop-filter: blur(10px);
            border: 1px solid rgba({accent_rgb}, 0.24) !important;
            border-radius: 14px !important;
            padding: 12px 14px !important;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.30), inset 0 1px 0 rgba(255, 255, 255, 0.06) !important;
            transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease !important;
          }}
          [data-testid="stMetric"]:hover {{
            transform: translateY(-2px);
            border-color: rgba({accent_rgb}, 0.58) !important;
            box-shadow: 0 12px 28px rgba({accent_rgb}, 0.16) !important;
          }}
          [data-testid="stMetricLabel"] {{
            color: #94A3B8 !important;
            font-weight: 600 !important;
            font-size: 0.76rem !important;
          }}
          [data-testid="stMetricValue"] {{
            color: #F8FAFC !important;
            font-family: 'Poppins', 'Inter', sans-serif !important;
            font-weight: 700 !important;
          }}

          /* Section Headings & Bordered Containers */
          [data-testid="stSubheader"], h2, h3 {{
            color: #F8FAFC !important;
            border-left: 3px solid {accent};
            padding-left: 8px;
          }}
          [data-testid="stVerticalBlockBorderWrapper"] {{
            border-radius: 14px !important;
            border-color: rgba({accent_rgb}, 0.20) !important;
            background: rgba(6, 13, 27, 0.42);
            backdrop-filter: blur(6px);
          }}

          /* Tabs */
          .stTabs [data-baseweb="tab-list"] {{
            gap: 6px;
            background: rgba(8, 20, 38, 0.72);
            padding: 4px;
            border-radius: 11px;
            border: 1px solid rgba({accent_rgb}, 0.20);
          }}
          .stTabs [data-baseweb="tab"] {{
            border-radius: 8px !important;
            color: #94A3B8 !important;
            font-weight: 600 !important;
          }}
          .stTabs [aria-selected="true"] {{
            background: linear-gradient(90deg, rgba({accent_rgb}, 0.28), rgba({accent_rgb}, 0.14)) !important;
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
