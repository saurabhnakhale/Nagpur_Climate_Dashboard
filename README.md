# Nagpur Municipal Corporation (NMC) Map & Zone-Ward Export

Is folder mein Nagpur Municipal Corporation (NMC) ke **sabhi 38 Prabhags (Wards)** aur **10 Urban Zones** ka complete GIS boundary data, centroids, aur mapping utilities hain. Aap is folder ko seedha kisi bhi dusre project (React, Next.js, Leaflet, Mapbox, Python, QGIS, etc.) mein copy karke use kar sakte hain.

## Exported Files

1. **`nmc_wards_full.geojson`**
   - High-precision polygon boundaries for all **38 Prabhags**.
   - Har feature ke `properties` mein: `prabhagNo`, `prabhagName`, `zoneNo`, `zoneName`, `zoneFullName`, `centroid` (`{ lat, lng }`), plus original `name` & `description`.
2. **`nmc_wards_simplified.geojson`**
   - Same 38 Prabhags & enriched properties, lightweight polygons (fast web/mobile rendering ke liye).
3. **`nmc_zones_wards_mapping.json`**
   - Clean JSON jisme Nagpur ka map center (`21.1458, 79.0882`), default zoom (`11.7`), **10 Zones** ki list (har zone ke under aane wale prabhag numbers), aur **38 Prabhags** ke centroids & zone mappings hain.
4. **`wardMapping.ts`**
   - Zero-dependency TypeScript/JS helper utilities:
     - `PRABHAG_ZONE_MAPPINGS` & `WARD_TO_ZONE_MAP`
     - `getZoneForWard(wardName)`
     - `detectWardFromCoordinates(lat, lng, geoData)` (Lat/Lng se automatic Prabhag & Zone detect karne ke liye)

## Quick Usage (Leaflet / React / Next.js)

```ts
import L from 'leaflet';
import { NAGPUR_CENTER, NAGPUR_DEFAULT_ZOOM, detectWardFromCoordinates } from './wardMapping';

const map = L.map('map').setView(NAGPUR_CENTER, NAGPUR_DEFAULT_ZOOM);
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png').addTo(map);

fetch('/nmc_wards_simplified.geojson')
  .then((res) => res.json())
  .then((geoData) => {
    L.geoJSON(geoData, {
      onEachFeature: (feature, layer) => {
        const { prabhagName, zoneFullName } = feature.properties;
        layer.bindPopup(`<b>${prabhagName}</b><br/>Zone: ${zoneFullName}`);
      },
    }).addTo(map);
  });
```
