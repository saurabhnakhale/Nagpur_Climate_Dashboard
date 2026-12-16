from pathlib import Path
from typing import Any

import pandas as pd
import requests
import streamlit as st

WATER_DIR = Path(__file__).resolve().parent / "data" / "water"

# ── Official Standards (Drinking Water vs Surface Water) ──────────────────────
CPCB_SURFACE_LIMITS = {
    "pH": (6.5, 8.5, "-"),
    "DO": (4.0, None, "mg/L"),       # min 4.0 mg/L for Class C
    "BOD": (None, 3.0, "mg/L"),      # max 3.0 mg/L
    "Total Coliform (TC)": (None, 5000.0, "CFU/100mL"),
}

BIS_DRINKING_LIMITS = {
    "pH": (6.5, 8.5, "-"),
    "TDS": (None, 500.0, "mg/L"),
    "Total Alkalinity": (None, 200.0, "mg/L"),
    "Total Hardness": (None, 200.0, "mg/L"),
    "Total Coliform (TC)": (None, 0.0, "CFU/100mL"),
}

OCW_VERIFIED_INFRA = {
    "operator": "Orange City Water Pvt. Ltd. (OCW) · NMC PPP",
    "water_treatment_plants": 5,
    "reservoirs_esr": 68,
    "pipeline_network_km": "2,000+ km",
    "key_wtps": "Pench-IV (115 MLD), Kanhan (240 MLD) + Pench I/II/III",
    "helpline": "1800-266-9899",
    "source_url": "https://www.ocwindia.com/Water_management",
    "esr_source": "NMC Environment Status Report 2023–24 (p.134)",
}


@st.cache_data(ttl=3600, show_spinner=False)
def load_idsp_outbreaks() -> tuple[pd.DataFrame, str]:
    """Load deduplicated IDSP Maharashtra & Nagpur water-borne outbreak records."""
    path = WATER_DIR / "idsp_outbreaks_mh_nagpur.csv"
    if not path.exists():
        return pd.DataFrame(), "Data Not Available"
    df = pd.read_csv(path)
    if df.empty:
        return df, "Data Not Available"
    return df, "IDSP Weekly Outbreak Reports (MoHFW)"


@st.cache_data(ttl=3600, show_spinner=False)
def load_esr_water_quality() -> tuple[pd.DataFrame, str]:
    """Load Chapter 6 Lake & Surface Water Quality extracted from NMC ESR 2022–23 & 2023–24."""
    path = WATER_DIR / "nmc_esr_water_quality.csv"
    if not path.exists():
        return pd.DataFrame(), "Data Not Available"
    df = pd.read_csv(path)
    return df, "NMC ESR 2022–23 & 2023–24 (Chapter 6)"


@st.cache_data(ttl=3600, show_spinner=False)
def load_esr_stp_inventory() -> pd.DataFrame:
    """Load NMC Sewage Treatment Plant inventory extracted from ESR Table 6.3."""
    path = WATER_DIR / "nmc_esr_stp_inventory.csv"
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_openmeteo_flood(lat: float = 21.1458, lon: float = 79.0882) -> tuple[pd.DataFrame, str]:
    """Fetch modelled river discharge (GloFAS) from Open-Meteo Flood API."""
    url = "https://flood-api.open-meteo.com/v1/flood"
    for _ in range(2):
        try:
            r = requests.get(
                url,
                params={"latitude": lat, "longitude": lon, "daily": "river_discharge", "past_days": 30, "forecast_days": 7},
                timeout=12,
            )
            r.raise_for_status()
            daily = r.json().get("daily", {})
            if daily and daily.get("time"):
                df = pd.DataFrame({
                    "Date": pd.to_datetime(daily["time"]),
                    "River Discharge (m³/s)": daily.get("river_discharge", []),
                })
                df["DateLabel"] = df["Date"].dt.strftime("%d %b")
                return df, "Open-Meteo Flood API (GloFAS Modelled)"
        except Exception:
            continue
    return pd.DataFrame(), "Data Not Available"


@st.cache_data(ttl=86400, show_spinner=False)
def fetch_osm_water_sanitation() -> tuple[pd.DataFrame, str]:
    """Fetch water & sanitation features via Overpass API with local fallback."""
    query = """
    [out:json][timeout:15];
    (
      node["amenity"~"drinking_water|toilets"](21.06,78.98,21.23,79.19);
      nwr["man_made"~"water_tower|water_works|wastewater_plant|water_well|pumping_station"](21.06,78.98,21.23,79.19);
    );
    out center 250;
    """
    for ep in ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]:
        try:
            r = requests.post(
                ep,
                data={"data": query},
                headers={"User-Agent": "NagpurClimate360/1.0", "Accept": "application/json"},
                timeout=15,
            )
            if r.status_code == 200 and r.text.strip().startswith("{"):
                rows = []
                for el in r.json().get("elements", []):
                    tags = el.get("tags", {})
                    lat = el.get("lat") or (el.get("center") or {}).get("lat")
                    lon = el.get("lon") or (el.get("center") or {}).get("lon")
                    if lat is None or lon is None:
                        continue
                    if tags.get("man_made") == "water_works":
                        cat = "Water Treatment Plant"
                    elif tags.get("man_made") == "water_tower":
                        cat = "Water Tank / ESR"
                    elif tags.get("amenity") == "drinking_water":
                        cat = "Drinking Water Point"
                    elif tags.get("man_made") == "water_well":
                        cat = "Borewell / Well"
                    elif tags.get("man_made") == "pumping_station":
                        cat = "Water Pump Station"
                    elif tags.get("man_made") == "wastewater_plant":
                        cat = "Sewage Treatment Plant"
                    elif tags.get("amenity") == "toilets":
                        cat = "Public Toilet"
                    else:
                        cat = "Water/Sanitation Facility"
                    rows.append({
                        "osm_id": f"{el.get('type')}/{el.get('id')}",
                        "name": tags.get("name") or f"Unverified {cat}",
                        "category": cat,
                        "lat": float(lat),
                        "lon": float(lon),
                        "verified_name": bool(tags.get("name")),
                        "source": "OpenStreetMap Overpass API (ODbL)",
                    })
                if rows:
                    df = pd.DataFrame(rows).drop_duplicates(subset=["osm_id"])
                    return df, "OpenStreetMap Overpass API (Live)"
        except Exception:
            continue

    local_path = WATER_DIR / "osm_water_sanitation.csv"
    if local_path.exists():
        df = pd.read_csv(local_path)
        if not df.empty:
            return df, "OpenStreetMap Local Snapshot (ODbL)"
    return pd.DataFrame(), "Data Not Available"


def check_surface_water_compliance(param: str, val: float) -> str:
    """Evaluate surface water against CPCB Class C limits (never used for drinking safety)."""
    if param not in CPCB_SURFACE_LIMITS or pd.isna(val):
        return "Reference Only"
    lo, hi, _ = CPCB_SURFACE_LIMITS[param]
    if lo is not None and val < lo:
        return "Below CPCB Limit"
    if hi is not None and val > hi:
        return "Exceeds CPCB Limit"
    return "Within CPCB Limit"
