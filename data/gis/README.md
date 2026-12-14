# Nagpur GIS Data Directory (`data/gis`)

All spatial datasets in this directory use **WGS84 (`EPSG:4326`)** coordinates.

## Verified Included Datasets
1. `nmc_wards_38.geojson` — 38 NMC Prabhag (Ward) boundaries (`prabhagNo`, `prabhagName`, `zoneNo`, `zoneName`, `zoneFullName`, `centroid`).
2. `nmc_zones_10.geojson` — 10 NMC Administrative Zone polygons dissolved via GeoPandas.
3. `nmc_health_facilities_sheet.csv` — Snapshot of the authorized NMC UPHC & UHWC Google Sheet (live-synced with fallback).

## Optional Authorized Upload Schemas
- **Disease Surveillance (`disease_surveillance.csv`):** `date, zone, ward_no, disease, cases`
- **Population & Vulnerability (`population_vulnerability.csv`):** `ward_no, population, elderly_pct, slum_pct, vulnerability_index`
- **Flood / Waterlogging (`flood_waterlogging.csv`):** `name, lat, lon, severity, category, ward_no`
- **Emergency Facilities (`emergency_facilities.csv`):** `name, category, lat, lon, capacity, ward_no` (`category` in `Cooling Centre`, `Emergency Shelter`, `Emergency Response`)
- **Hospitals (`hospitals.csv`):** `name, type, lat, lon, beds, ward_no` (`type` in `Government`, `Private`)
- **AQI Monitoring Stations (`aqi_stations.csv`):** `station_name, lat, lon, aqi, pm25, pm10, source`
