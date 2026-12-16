import io
import re
from pathlib import Path
from typing import Any

import pandas as pd
import requests
import streamlit as st

WATER_DIR = Path(__file__).resolve().parent / "data" / "water"
NAGPUR_WBD_SHEET_BASE = (
    "https://docs.google.com/spreadsheets/d/e/"
    "2PACX-1vQjC8StN7a2den66UIrHOhljHBeF8mASD_j6Fmu5C5xNEp2tWbkV_YDgTMzKujFjPni4u-T4GWj1Thn"
    "/pub?output=csv"
)
NAGPUR_WBD_GIDS = {
    "linelist": "0",
    "water_sample": "246840870",
    "high_risk": "893083487",
    "event": "1177415409",
    "outbreak": "1614269266",
}
NAG_LAT_MIN, NAG_LAT_MAX = 20.90, 21.35
NAG_LON_MIN, NAG_LON_MAX = 78.85, 79.35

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


def _fetch_nagpur_wbd_tab(tab_key: str, header: int | None = 0) -> pd.DataFrame:
    """Fetch a tab from the Nagpur NMC Water-Borne Disease & Water Sample Google Sheet."""
    gid = NAGPUR_WBD_GIDS[tab_key]
    try:
        r = requests.get(f"{NAGPUR_WBD_SHEET_BASE}&gid={gid}", timeout=15)
        r.raise_for_status()
        return pd.read_csv(io.BytesIO(r.content), header=header)
    except Exception:
        return pd.DataFrame()


def _parse_lat_lon_str(val: Any) -> tuple[float | None, float | None]:
    if pd.isna(val):
        return None, None
    nums = re.findall(r"[-+]?\d+\.\d+", str(val))
    if len(nums) >= 2:
        lat, lon = float(nums[0]), float(nums[1])
        if NAG_LAT_MIN <= lat <= NAG_LAT_MAX and NAG_LON_MIN <= lon <= NAG_LON_MAX:
            return lat, lon
    return None, None


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_nmc_wbd_linelist_agg() -> tuple[pd.DataFrame, str]:
    """Fetch and strictly aggregate/de-identify Nagpur WBD Linelist (no patient PII retained)."""
    raw = _fetch_nagpur_wbd_tab("linelist", header=0)
    if not raw.empty and {"Month", "Zone", "Diagnosis"}.issubset(set(raw.columns)):
        df = raw[["Month", "Zone", "Diagnosis", "Hospital", "M/F"]].copy()
        df["Month"] = df["Month"].astype(str).str.strip()
        df["Zone"] = df["Zone"].astype(str).str.strip()
        df["Diagnosis"] = df["Diagnosis"].fillna("Unspecified").astype(str).str.strip()
        df["Hospital"] = df["Hospital"].fillna("Unspecified").astype(str).str.strip()
        df["Sex"] = df["M/F"].fillna("U").astype(str).str.strip()
        agg = (
            df.groupby(["Month", "Zone", "Diagnosis", "Hospital", "Sex"], as_index=False)
            .size()
            .rename(columns={"size": "Cases"})
        )
        return agg, "NMC Nagpur WBD Sheet (Aggregated, De-identified)"

    local = WATER_DIR / "nmc_wbd_linelist_agg.csv"
    if local.exists():
        return pd.read_csv(local), "NMC Nagpur WBD Local Snapshot (De-identified)"
    return pd.DataFrame(), "Data Not Available"


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_nmc_water_samples() -> tuple[pd.DataFrame, pd.DataFrame, str]:
    """Fetch Nagpur monthly and zone-wise Potable vs Not Potable water sample lab statistics."""
    raw = _fetch_nagpur_wbd_tab("water_sample", header=None)
    if not raw.empty:
        df = raw.dropna(how="all").reset_index(drop=True)
        monthly_rows = []
        # Summary block at top (rows with 'No. of water sample sent to lab', 'Not potable', 'Potable')
        if len(df) >= 5:
            months = [str(x).strip() for x in df.iloc[1, 1:].tolist() if pd.notna(x)]
            sent_vals = df.iloc[2, 1 : 1 + len(months)].tolist()
            not_pot_vals = df.iloc[3, 1 : 1 + len(months)].tolist()
            pot_vals = df.iloc[4, 1 : 1 + len(months)].tolist()
            for m, s, np_v, p_v in zip(months, sent_vals, not_pot_vals, pot_vals):
                s_n = pd.to_numeric(s, errors="coerce")
                np_n = pd.to_numeric(np_v, errors="coerce")
                p_n = pd.to_numeric(p_v, errors="coerce")
                if pd.notna(s_n):
                    monthly_rows.append({
                        "Month": m,
                        "Samples Sent": int(s_n),
                        "Potable": int(p_n) if pd.notna(p_n) else 0,
                        "Not Potable": int(np_n) if pd.notna(np_n) else 0,
                        "Not Potable (%)": round((float(np_n) / float(s_n) * 100.0) if s_n else 0.0, 1),
                    })
        # Zone-wise monthly blocks below
        zone_rows = []
        cur_month = None
        for _, r in df.iloc[5:].iterrows():
            c0 = str(r[0]).strip() if pd.notna(r[0]) else ""
            c1 = str(r[1]).strip() if pd.notna(r[1]) else ""
            if c0 and c1 == "" and re.match(r"^[A-Za-z]{3,9}-\d{2}$", c0):
                cur_month = c0
                continue
            if c0.lower().startswith("zone ") and cur_month:
                s_n = pd.to_numeric(r[2], errors="coerce")
                p_n = pd.to_numeric(r[3], errors="coerce")
                np_n = pd.to_numeric(r[4], errors="coerce")
                zone_rows.append({
                    "Month": cur_month,
                    "Zone": c0,
                    "Zone Name": c1,
                    "Samples Sent": int(s_n) if pd.notna(s_n) else 0,
                    "Potable": int(p_n) if pd.notna(p_n) else 0,
                    "Not Potable": int(np_n) if pd.notna(np_n) else 0,
                })
        m_df = pd.DataFrame(monthly_rows)
        z_df = pd.DataFrame(zone_rows)
        if not m_df.empty:
            return m_df, z_df, "NMC Nagpur Water Lab Sheet"

    lm = WATER_DIR / "nmc_water_samples_monthly.csv"
    lz = WATER_DIR / "nmc_water_samples_zone.csv"
    if lm.exists():
        return pd.read_csv(lm), (pd.read_csv(lz) if lz.exists() else pd.DataFrame()), "NMC Water Lab Local Snapshot"
    return pd.DataFrame(), pd.DataFrame(), "Data Not Available"


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_nmc_wbd_high_risk_areas() -> pd.DataFrame:
    """Fetch Nagpur Water-Borne Disease High-Risk Areas with exact Lat/Lon."""
    raw = _fetch_nagpur_wbd_tab("high_risk", header=0)
    if not raw.empty and "Latitude and Longitude" in raw.columns:
        df = raw.copy()
        df["Zone"] = df["Zone"].ffill().astype(str).str.strip()
        df["Zone Name"] = df["Zone Name"].ffill().astype(str).str.strip()
        coords = df["Latitude and Longitude"].apply(_parse_lat_lon_str)
        df["lat"] = [c[0] for c in coords]
        df["lon"] = [c[1] for c in coords]
        df = df.dropna(subset=["Area", "lat", "lon"]).reset_index(drop=True)
        return df[["Zone", "Zone Name", "Area", "lat", "lon"]]
    local = WATER_DIR / "nmc_wbd_high_risk_areas.csv"
    return pd.read_csv(local) if local.exists() else pd.DataFrame()


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_nmc_wbd_events_and_outbreaks() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fetch Nagpur WBD Events and Outbreaks with exact Lat/Lon coordinates."""
    def _parse_ev(tab_key: str, kind: str) -> pd.DataFrame:
        raw = _fetch_nagpur_wbd_tab(tab_key, header=None)
        if raw.empty or raw.shape[1] < 7:
            return pd.DataFrame()
        # Outbreak tab omits Prabhag col (Area=4, Disease=5, Map/Location=6)
        # Event tab includes Prabhag col (Prabhag=4, Area=5, Disease=6, Map/Location=7)
        if kind == "Outbreak":
            df = pd.DataFrame({
                "Month": raw.iloc[2:, 1],
                "Zone Name": raw.iloc[2:, 2],
                "Zone No": raw.iloc[2:, 3],
                "Prabhag": None,
                "Area": raw.iloc[2:, 4],
                "Disease": raw.iloc[2:, 5],
                "Map/Location": raw.iloc[2:, 6],
            })
        else:
            df = pd.DataFrame({
                "Month": raw.iloc[2:, 1],
                "Zone Name": raw.iloc[2:, 2],
                "Zone No": raw.iloc[2:, 3],
                "Prabhag": raw.iloc[2:, 4],
                "Area": raw.iloc[2:, 5],
                "Disease": raw.iloc[2:, 6],
                "Map/Location": raw.iloc[2:, 7] if raw.shape[1] > 7 else None,
            })
        coords = df["Map/Location"].apply(_parse_lat_lon_str)
        df["lat"] = [c[0] for c in coords]
        df["lon"] = [c[1] for c in coords]
        df["Record Type"] = kind
        return df.dropna(subset=["Disease", "lat", "lon"]).reset_index(drop=True)

    ev_df = _parse_ev("event", "Event")
    ob_df = _parse_ev("outbreak", "Outbreak")
    if ev_df.empty and (WATER_DIR / "nmc_wbd_events.csv").exists():
        ev_df = pd.read_csv(WATER_DIR / "nmc_wbd_events.csv")
    if ob_df.empty and (WATER_DIR / "nmc_wbd_outbreaks.csv").exists():
        ob_df = pd.read_csv(WATER_DIR / "nmc_wbd_outbreaks.csv")
    return ev_df, ob_df
