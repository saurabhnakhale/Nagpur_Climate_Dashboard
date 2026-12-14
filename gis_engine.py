import io
import re
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
import requests
import streamlit as st

GIS_DIR = Path(__file__).resolve().parent / "data" / "gis"
SHEET_CSV_URL = (
    "https://docs.google.com/spreadsheets/d/e/"
    "2PACX-1vQpVXPVI41hq4wpPAcPHLyA-wSkYLQYkTcdal_5KzAXd5lmMjSa7k_zD8sQtyI8l02163wWEiiadQI0"
    "/pub?output=csv"
)

# Nagpur WGS84 EPSG:4326 validation bounding box
NAGPUR_LAT_MIN, NAGPUR_LAT_MAX = 20.85, 21.45
NAGPUR_LON_MIN, NAGPUR_LON_MAX = 78.75, 79.45

UPLOAD_SCHEMAS: dict[str, dict[str, Any]] = {
    "disease_surveillance": {
        "label": "Vector-Borne Disease Surveillance",
        "required": ["date", "zone", "ward_no", "disease", "cases"],
        "has_coords": False,
        "sample": [
            {"date": "2026-08-01", "zone": "7 Satranjipura", "ward_no": 5, "disease": "Dengue", "cases": 6},
            {"date": "2026-08-01", "zone": "8 Lakadganj", "ward_no": 24, "disease": "Malaria", "cases": 4},
            {"date": "2026-08-08", "zone": "6 Gandhibag", "ward_no": 18, "disease": "Dengue", "cases": 8},
        ],
    },
    "population_vulnerability": {
        "label": "Population & Vulnerability",
        "required": ["ward_no", "population", "elderly_pct", "slum_pct", "vulnerability_index"],
        "has_coords": False,
        "sample": [
            {"ward_no": 5, "population": 64500, "elderly_pct": 11.2, "slum_pct": 28.4, "vulnerability_index": 72.5},
            {"ward_no": 24, "population": 71200, "elderly_pct": 9.8, "slum_pct": 31.0, "vulnerability_index": 76.0},
        ],
    },
    "flood_waterlogging": {
        "label": "Flood & Waterlogging Hotspots",
        "required": ["name", "lat", "lon", "severity", "category", "ward_no"],
        "has_coords": True,
        "sample": [
            {"name": "Nag Nadi Lowland Stretch", "lat": 21.1325, "lon": 79.0860, "severity": "High", "category": "Flood-Prone", "ward_no": 33},
            {"name": "Narendra Nagar Underpass", "lat": 21.1060, "lon": 79.0695, "severity": "Critical", "category": "Waterlogging", "ward_no": 35},
        ],
    },
    "emergency_facilities": {
        "label": "Emergency Management (Cooling / Shelters / Response)",
        "required": ["name", "category", "lat", "lon", "capacity", "ward_no"],
        "has_coords": True,
        "sample": [
            {"name": "NMC Cooling Centre - Mahal", "category": "Cooling Centre", "lat": 21.1455, "lon": 79.1045, "capacity": 120, "ward_no": 19},
            {"name": "Relief Shelter - Lakadganj", "category": "Emergency Shelter", "lat": 21.1530, "lon": 79.1360, "capacity": 250, "ward_no": 24},
        ],
    },
    "hospitals": {
        "label": "Government & Private Hospitals",
        "required": ["name", "type", "lat", "lon", "beds", "ward_no"],
        "has_coords": True,
        "sample": [
            {"name": "GMCH Nagpur", "type": "Government", "lat": 21.1255, "lon": 79.0954, "beds": 1400, "ward_no": 33},
            {"name": "Mayo Hospital (IGGMC)", "type": "Government", "lat": 21.1544, "lon": 79.0962, "beds": 900, "ward_no": 18},
        ],
    },
    "aqi_stations": {
        "label": "AQI Monitoring Stations",
        "required": ["station_name", "lat", "lon", "aqi", "pm25", "pm10", "source"],
        "has_coords": True,
        "sample": [
            {"station_name": "Civil Lines CAAQMS", "lat": 21.1530, "lon": 79.0720, "aqi": 112, "pm25": 48.5, "pm10": 92.0, "source": "CPCB/MPCB"},
        ],
    },
}


def _extract_ward_no(val: Any) -> int | None:
    if pd.isna(val):
        return None
    m = re.search(r"\d+", str(val))
    if not m:
        return None
    num = int(m.group())
    return num if 1 <= num <= 38 else None


def _parse_sheet_dataframe(raw: pd.DataFrame) -> pd.DataFrame:
    """Parse side-by-side UPHC (cols 0..5) and UHWC (cols 7..11) tables from the Google Sheet."""
    records: list[dict[str, Any]] = []

    # Left table: NMC UPHC Hospitals
    if raw.shape[1] >= 6:
        uphc = raw.iloc[2:, 0:6].copy()
        uphc.columns = ["name", "lat", "lon", "zone_name", "ward_raw", "ward_num"]
        for _, r in uphc.dropna(subset=["name", "lat", "lon"]).iterrows():
            records.append({
                "facility_type": "UPHC",
                "name": str(r["name"]).strip(),
                "lat": r["lat"],
                "lon": r["lon"],
                "zone_name": str(r["zone_name"]).strip() if pd.notna(r["zone_name"]) else "Unknown",
                "prabhagNo": _extract_ward_no(r["ward_num"]) or _extract_ward_no(r["ward_raw"]),
                "source": "NMC UPHC Google Sheet",
            })

    # Right table: NMC UHWC Hospitals
    if raw.shape[1] >= 12:
        uhwc = raw.iloc[2:, 7:12].copy()
        uhwc.columns = ["name", "lat", "lon", "zone_name", "ward_raw"]
        for _, r in uhwc.dropna(subset=["name", "lat", "lon"]).iterrows():
            records.append({
                "facility_type": "UHWC",
                "name": str(r["name"]).strip(),
                "lat": r["lat"],
                "lon": r["lon"],
                "zone_name": str(r["zone_name"]).strip() if pd.notna(r["zone_name"]) else "Unknown",
                "prabhagNo": _extract_ward_no(r["ward_raw"]),
                "source": "NMC UHWC Google Sheet",
            })

    df = pd.DataFrame(records)
    if df.empty:
        return df

    df["lat"] = pd.to_numeric(df["lat"], errors="coerce")
    df["lon"] = pd.to_numeric(df["lon"], errors="coerce")
    df = df.dropna(subset=["lat", "lon"])
    df = df[
        df["lat"].between(NAGPUR_LAT_MIN, NAGPUR_LAT_MAX)
        & df["lon"].between(NAGPUR_LON_MIN, NAGPUR_LON_MAX)
    ]
    df = df.drop_duplicates(subset=["facility_type", "name", "lat", "lon"]).reset_index(drop=True)
    return df


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_nmc_health_facilities() -> tuple[pd.DataFrame, str]:
    """Fetch NMC UPHC & UHWC facilities from Google Sheet CSV with local snapshot fallback."""
    try:
        resp = requests.get(SHEET_CSV_URL, timeout=15)
        resp.raise_for_status()
        raw = pd.read_csv(io.BytesIO(resp.content), header=None)
        df = _parse_sheet_dataframe(raw)
        if not df.empty:
            return df, "Live Google Sheet (Verified NMC UPHC & UHWC)"
    except Exception:
        pass

    local_path = GIS_DIR / "nmc_health_facilities_sheet.csv"
    if local_path.exists():
        raw = pd.read_csv(local_path, header=None)
        df = _parse_sheet_dataframe(raw)
        if not df.empty:
            return df, "Local Verified Snapshot (data/gis/nmc_health_facilities_sheet.csv)"

    return pd.DataFrame(), "Data Not Available"


@st.cache_data(ttl=3600, show_spinner=False)
def load_wards_gdf() -> gpd.GeoDataFrame | None:
    """Load 38 NMC Prabhag polygons in WGS84 (EPSG:4326)."""
    path = GIS_DIR / "nmc_wards_38.geojson"
    if not path.exists():
        return None
    gdf = gpd.read_file(path)
    if gdf.crs is None or gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(epsg=4326)
    gdf["prabhagNo"] = pd.to_numeric(gdf["prabhagNo"], errors="coerce").astype(int)
    return gdf


@st.cache_data(ttl=3600, show_spinner=False)
def load_zones_gdf() -> gpd.GeoDataFrame | None:
    """Load 10 dissolved NMC Zone polygons in WGS84 (EPSG:4326)."""
    path = GIS_DIR / "nmc_zones_10.geojson"
    if not path.exists():
        return None
    gdf = gpd.read_file(path)
    if gdf.crs is None or gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(epsg=4326)
    gdf["zoneNo"] = pd.to_numeric(gdf["zoneNo"], errors="coerce").astype(int)
    return gdf


@st.cache_data(ttl=86400, show_spinner=False)
def fetch_osm_nagpur_features() -> dict[str, list[dict[str, Any]]]:
    """Fetch verified OpenStreetMap water bodies and green cover centroids/polygons for Nagpur."""
    overpass_url = "https://overpass-api.de/api/interpreter"
    query = """
    [out:json][timeout:10];
    (
      way["natural"="water"](21.05,78.98,21.24,79.20);
      relation["natural"="water"](21.05,78.98,21.24,79.20);
      way["waterway"="river"](21.05,78.98,21.24,79.20);
      way["leisure"="park"]["name"](21.05,78.98,21.24,79.20);
      way["landuse"="forest"]["name"](21.05,78.98,21.24,79.20);
    );
    out center 120;
    """
    water: list[dict[str, Any]] = []
    green: list[dict[str, Any]] = []
    try:
        r = requests.post(overpass_url, data={"data": query}, timeout=10)
        r.raise_for_status()
        for el in r.json().get("elements", []):
            tags = el.get("tags", {})
            c = el.get("center")
            if not c:
                continue
            item = {
                "name": tags.get("name", "Unnamed Feature"),
                "lat": float(c["lat"]),
                "lon": float(c["lon"]),
                "kind": tags.get("waterway") or tags.get("natural") or tags.get("leisure") or tags.get("landuse") or "feature",
            }
            if tags.get("natural") == "water" or tags.get("waterway"):
                water.append(item)
            else:
                green.append(item)
    except Exception:
        pass
    return {"water": water, "green": green}


def validate_uploaded_csv(df_raw: pd.DataFrame, schema_key: str) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Validate uploaded CSV against schema, WGS84 bounds, dates, missing values, and duplicates."""
    spec = UPLOAD_SCHEMAS[schema_key]
    df = df_raw.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]

    missing_cols = [c for c in spec["required"] if c not in df.columns]
    if missing_cols:
        return pd.DataFrame(), {
            "ok": False,
            "error": f"Missing required columns: {', '.join(missing_cols)}",
        }

    initial_rows = len(df)
    if "date" in spec["required"]:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        df = df.dropna(subset=["date"])

    if "ward_no" in df.columns:
        df["ward_no"] = pd.to_numeric(df["ward_no"], errors="coerce")
        df = df[df["ward_no"].between(1, 38)]
        df["ward_no"] = df["ward_no"].astype(int)

    out_of_bounds = 0
    if spec["has_coords"]:
        df["lat"] = pd.to_numeric(df["lat"], errors="coerce")
        df["lon"] = pd.to_numeric(df["lon"], errors="coerce")
        df = df.dropna(subset=["lat", "lon"])
        in_box = df["lat"].between(NAGPUR_LAT_MIN, NAGPUR_LAT_MAX) & df["lon"].between(NAGPUR_LON_MIN, NAGPUR_LON_MAX)
        out_of_bounds = int((~in_box).sum())
        df = df[in_box]

    if "cases" in df.columns:
        df["cases"] = pd.to_numeric(df["cases"], errors="coerce").clip(lower=0)
        df = df.dropna(subset=["cases"])

    before_dedup = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    duplicates_removed = before_dedup - len(df)

    return df, {
        "ok": True,
        "initial_rows": initial_rows,
        "valid_rows": len(df),
        "out_of_bounds_dropped": out_of_bounds,
        "duplicates_removed": duplicates_removed,
        "invalid_dropped": initial_rows - len(df) - duplicates_removed,
    }


def build_ward_gis_gdf(
    wards_gdf: gpd.GeoDataFrame,
    prabhag_df: pd.DataFrame,
    facilities_df: pd.DataFrame,
    uploaded: dict[str, pd.DataFrame],
) -> gpd.GeoDataFrame:
    """Join 38 Prabhag polygons with climate estimates, verified health facility counts, and uploaded data."""
    merged = wards_gdf.merge(
        prabhag_df.drop(columns=["lat", "lon"], errors="ignore"),
        on="prabhagNo",
        how="left",
    )

    # Verified NMC UPHC & UHWC counts per ward
    if not facilities_df.empty and "prabhagNo" in facilities_df.columns:
        uphc_cnt = (
            facilities_df[facilities_df["facility_type"] == "UPHC"]
            .groupby("prabhagNo")
            .size()
            .rename("UPHC Count")
        )
        uhwc_cnt = (
            facilities_df[facilities_df["facility_type"] == "UHWC"]
            .groupby("prabhagNo")
            .size()
            .rename("UHWC Count")
        )
        merged = merged.merge(uphc_cnt, on="prabhagNo", how="left").merge(uhwc_cnt, on="prabhagNo", how="left")
    else:
        merged["UPHC Count"] = 0
        merged["UHWC Count"] = 0

    merged["UPHC Count"] = merged["UPHC Count"].fillna(0).astype(int)
    merged["UHWC Count"] = merged["UHWC Count"].fillna(0).astype(int)
    merged["Total NMC Facilities"] = merged["UPHC Count"] + merged["UHWC Count"]

    # Optional authorized population & vulnerability data
    pop_df = uploaded.get("population_vulnerability")
    if pop_df is not None and not pop_df.empty:
        pop_agg = pop_df.groupby("ward_no", as_index=False).agg({
            "population": "sum",
            "elderly_pct": "mean",
            "slum_pct": "mean",
            "vulnerability_index": "mean",
        }).rename(columns={"ward_no": "prabhagNo"})
        merged = merged.merge(pop_agg, on="prabhagNo", how="left")
        area_km2 = merged.to_crs(epsg=32644).geometry.area / 1e6
        merged["Pop Density (/km²)"] = (merged["population"] / area_km2.replace(0, 1)).round(0)
    else:
        merged["population"] = pd.NA
        merged["vulnerability_index"] = pd.NA
        merged["Pop Density (/km²)"] = pd.NA

    # Optional authorized disease surveillance data
    dis_df = uploaded.get("disease_surveillance")
    if dis_df is not None and not dis_df.empty:
        dis_agg = dis_df.groupby("ward_no", as_index=False)["cases"].sum().rename(
            columns={"ward_no": "prabhagNo", "cases": "Disease Cases"}
        )
        merged = merged.merge(dis_agg, on="prabhagNo", how="left")
        merged["Disease Cases"] = merged["Disease Cases"].fillna(0).astype(int)
        if pop_df is not None and not pop_df.empty:
            merged["Incidence (/10k)"] = (
                (merged["Disease Cases"] / merged["population"].replace(0, pd.NA)) * 10000
            ).round(2)
        else:
            merged["Incidence (/10k)"] = pd.NA
    else:
        merged["Disease Cases"] = pd.NA
        merged["Incidence (/10k)"] = pd.NA

    return merged


def export_excel_report(
    wards_df: pd.DataFrame,
    zones_df: pd.DataFrame,
    facilities_df: pd.DataFrame,
    methodology_rows: list[dict[str, str]],
) -> bytes:
    """Create a multi-sheet Excel workbook (.xlsx) using openpyxl."""
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        wards_df.to_excel(writer, sheet_name="Ward_Risk_Summary", index=False)
        zones_df.to_excel(writer, sheet_name="Zone_Comparison", index=False)
        if not facilities_df.empty:
            facilities_df.to_excel(writer, sheet_name="NMC_Health_Facilities", index=False)
        pd.DataFrame(methodology_rows).to_excel(writer, sheet_name="Methodology_Provenance", index=False)
    return buf.getvalue()


def build_printable_html_report(
    kpis: dict[str, Any],
    zones_df: pd.DataFrame,
    wards_df: pd.DataFrame,
) -> str:
    """Generate a clean printable HTML GIS Intelligence Report."""
    top_wards = wards_df.sort_values("Risk Score", ascending=False).head(10)
    zone_table = zones_df.to_html(index=False, border=0, classes="tbl")
    ward_table = top_wards[
        ["Prabhag", "Zone", "Temperature (°C)", "5D Rain (mm)", "Drainage Risk", "Composite Risk", "Risk Score", "Total NMC Facilities"]
    ].to_html(index=False, border=0, classes="tbl")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"/>
<title>Nagpur GIS Climate & Health Intelligence Report</title>
<style>
body{{font-family:system-ui,-apple-system,sans-serif;margin:32px;color:#0f172a;line-height:1.5}}
h1,h2{{color:#0f2942;margin-bottom:6px}}
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:18px 0}}
.kpi{{border:1px solid #cbd5e1;border-radius:8px;padding:12px;background:#f8fafc}}
.kpi b{{font-size:20px;display:block;color:#0d9488}}
.tbl{{width:100%;border-collapse:collapse;margin:12px 0;font-size:12px}}
.tbl th,.tbl td{{border:1px solid #cbd5e1;padding:7px 9px;text-align:left}}
.tbl th{{background:#0f2942;color:#fff}}
.note{{background:#f1f5f9;border-left:4px solid #0d9488;padding:10px 14px;font-size:12px;margin:14px 0}}
@media print{{button{{display:none}}}}
</style></head><body>
<button onclick="window.print()">Print / Save as PDF</button>
<h1>Nagpur GIS Climate &amp; Public Health Intelligence Report</h1>
<p>Coordinate Reference System: WGS84 (EPSG:4326) · Scope: {kpis.get('scope', 'All Nagpur')}</p>
<div class="kpis">
  <div class="kpi">Zones<b>{kpis.get('zones')}</b></div>
  <div class="kpi">Wards (Prabhags)<b>{kpis.get('wards')}</b></div>
  <div class="kpi">High/Critical Risk Wards<b>{kpis.get('high_risk')}</b></div>
  <div class="kpi">Verified NMC Facilities<b>{kpis.get('facilities')}</b></div>
</div>
<div class="note">
<strong>Data Provenance &amp; Methodology:</strong> Ward boundaries (38 Prabhags) and UPHC/UHWC locations are verified NMC datasets.
Ward temperatures and 5-day rainfall are estimated/forecast spatial disaggregations from OpenWeather/Open-Meteo central feeds.
Risk Score = 0.45 * Normalized Heat + 0.35 * Drainage Risk + 0.20 * Forecast Rain.
</div>
<h2>Zone-Wise Comparative Summary</h2>
{zone_table}
<h2>Top 10 Highest-Risk Prabhags</h2>
{ward_table}
</body></html>"""
