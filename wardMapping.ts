/**
 * Nagpur Municipal Corporation (NMC) - Ward/Prabhag & Zone Mapping Utilities
 * Self-contained module for use in any TypeScript/JavaScript project.
 */

export const NAGPUR_CENTER: [number, number] = [21.1458, 79.0882];
export const NAGPUR_DEFAULT_ZOOM = 11.7;

export interface PrabhagZoneMapping {
  prabhagNo: number;
  prabhagName: string;
  zoneNo: number;
  zoneName: string;
  zoneFullName: string;
}

export const PRABHAG_ZONE_MAPPINGS: PrabhagZoneMapping[] = [
  { prabhagNo: 1, prabhagName: 'Prabhag No. 01', zoneNo: 10, zoneName: 'Mangalwari', zoneFullName: '10 Mangalwari' },
  { prabhagNo: 2, prabhagName: 'Prabhag No. 02', zoneNo: 9, zoneName: 'AashiNagar', zoneFullName: '9 AashiNagar' },
  { prabhagNo: 3, prabhagName: 'Prabhag No. 03', zoneNo: 9, zoneName: 'AashiNagar', zoneFullName: '9 AashiNagar' },
  { prabhagNo: 4, prabhagName: 'Prabhag No. 04', zoneNo: 8, zoneName: 'Lakadganj', zoneFullName: '8 Lakadganj' },
  { prabhagNo: 5, prabhagName: 'Prabhag No. 05', zoneNo: 7, zoneName: 'Satranjipura', zoneFullName: '7 Satranjipura' },
  { prabhagNo: 6, prabhagName: 'Prabhag No. 06', zoneNo: 9, zoneName: 'AashiNagar', zoneFullName: '9 AashiNagar' },
  { prabhagNo: 7, prabhagName: 'Prabhag No. 07', zoneNo: 9, zoneName: 'AashiNagar', zoneFullName: '9 AashiNagar' },
  { prabhagNo: 8, prabhagName: 'Prabhag No. 08', zoneNo: 6, zoneName: 'Gandhibag', zoneFullName: '6 Gandhibag' },
  { prabhagNo: 9, prabhagName: 'Prabhag No. 09', zoneNo: 10, zoneName: 'Mangalwari', zoneFullName: '10 Mangalwari' },
  { prabhagNo: 10, prabhagName: 'Prabhag No. 10', zoneNo: 10, zoneName: 'Mangalwari', zoneFullName: '10 Mangalwari' },
  { prabhagNo: 11, prabhagName: 'Prabhag No. 11', zoneNo: 10, zoneName: 'Mangalwari', zoneFullName: '10 Mangalwari' },
  { prabhagNo: 12, prabhagName: 'Prabhag No. 12', zoneNo: 2, zoneName: 'Dharmpeth', zoneFullName: '2 Dharmpeth' },
  { prabhagNo: 13, prabhagName: 'Prabhag No. 13', zoneNo: 2, zoneName: 'Dharmpeth', zoneFullName: '2 Dharmpeth' },
  { prabhagNo: 14, prabhagName: 'Prabhag No. 14', zoneNo: 2, zoneName: 'Dharmpeth', zoneFullName: '2 Dharmpeth' },
  { prabhagNo: 15, prabhagName: 'Prabhag No. 15', zoneNo: 2, zoneName: 'Dharmpeth', zoneFullName: '2 Dharmpeth' },
  { prabhagNo: 16, prabhagName: 'Prabhag No. 16', zoneNo: 1, zoneName: 'Laxmi Nagar', zoneFullName: '1 Laxmi Nagar' },
  { prabhagNo: 17, prabhagName: 'Prabhag No. 17', zoneNo: 4, zoneName: 'Dhantoli', zoneFullName: '4 Dhantoli' },
  { prabhagNo: 18, prabhagName: 'Prabhag No. 18', zoneNo: 6, zoneName: 'Gandhibag', zoneFullName: '6 Gandhibag' },
  { prabhagNo: 19, prabhagName: 'Prabhag No. 19', zoneNo: 6, zoneName: 'Gandhibag', zoneFullName: '6 Gandhibag' },
  { prabhagNo: 20, prabhagName: 'Prabhag No. 20', zoneNo: 7, zoneName: 'Satranjipura', zoneFullName: '7 Satranjipura' },
  { prabhagNo: 21, prabhagName: 'Prabhag No. 21', zoneNo: 7, zoneName: 'Satranjipura', zoneFullName: '7 Satranjipura' },
  { prabhagNo: 22, prabhagName: 'Prabhag No. 22', zoneNo: 6, zoneName: 'Gandhibag', zoneFullName: '6 Gandhibag' },
  { prabhagNo: 23, prabhagName: 'Prabhag No. 23', zoneNo: 8, zoneName: 'Lakadganj', zoneFullName: '8 Lakadganj' },
  { prabhagNo: 24, prabhagName: 'Prabhag No. 24', zoneNo: 8, zoneName: 'Lakadganj', zoneFullName: '8 Lakadganj' },
  { prabhagNo: 25, prabhagName: 'Prabhag No. 25', zoneNo: 8, zoneName: 'Lakadganj', zoneFullName: '8 Lakadganj' },
  { prabhagNo: 26, prabhagName: 'Prabhag No. 26', zoneNo: 5, zoneName: 'Nehru Nagar', zoneFullName: '5 Nehru Nagar' },
  { prabhagNo: 27, prabhagName: 'Prabhag No. 27', zoneNo: 5, zoneName: 'Nehru Nagar', zoneFullName: '5 Nehru Nagar' },
  { prabhagNo: 28, prabhagName: 'Prabhag No. 28', zoneNo: 5, zoneName: 'Nehru Nagar', zoneFullName: '5 Nehru Nagar' },
  { prabhagNo: 29, prabhagName: 'Prabhag No. 29', zoneNo: 3, zoneName: 'Hanuman Nagar', zoneFullName: '3 Hanuman Nagar' },
  { prabhagNo: 30, prabhagName: 'Prabhag No. 30', zoneNo: 5, zoneName: 'Nehru Nagar', zoneFullName: '5 Nehru Nagar' },
  { prabhagNo: 31, prabhagName: 'Prabhag No. 31', zoneNo: 3, zoneName: 'Hanuman Nagar', zoneFullName: '3 Hanuman Nagar' },
  { prabhagNo: 32, prabhagName: 'Prabhag No. 32', zoneNo: 3, zoneName: 'Hanuman Nagar', zoneFullName: '3 Hanuman Nagar' },
  { prabhagNo: 33, prabhagName: 'Prabhag No. 33', zoneNo: 4, zoneName: 'Dhantoli', zoneFullName: '4 Dhantoli' },
  { prabhagNo: 34, prabhagName: 'Prabhag No. 34', zoneNo: 3, zoneName: 'Hanuman Nagar', zoneFullName: '3 Hanuman Nagar' },
  { prabhagNo: 35, prabhagName: 'Prabhag No. 35', zoneNo: 4, zoneName: 'Dhantoli', zoneFullName: '4 Dhantoli' },
  { prabhagNo: 36, prabhagName: 'Prabhag No. 36', zoneNo: 1, zoneName: 'Laxmi Nagar', zoneFullName: '1 Laxmi Nagar' },
  { prabhagNo: 37, prabhagName: 'Prabhag No. 37', zoneNo: 1, zoneName: 'Laxmi Nagar', zoneFullName: '1 Laxmi Nagar' },
  { prabhagNo: 38, prabhagName: 'Prabhag No. 38', zoneNo: 1, zoneName: 'Laxmi Nagar', zoneFullName: '1 Laxmi Nagar' },
];

export const WARD_TO_ZONE_MAP: Record<string, string> = PRABHAG_ZONE_MAPPINGS.reduce(
  (acc, item) => {
    acc[String(item.prabhagNo)] = item.zoneFullName;
    acc[item.prabhagName] = item.zoneFullName;
    return acc;
  },
  {} as Record<string, string>
);

export function cleanWardName(rawWard?: string | number): string {
  if (rawWard === undefined || rawWard === null || rawWard === '') return 'Unknown';
  let v = String(rawWard).trim();
  if (v.endsWith('.0')) v = v.slice(0, -2);
  v = v.replace(/^(prabhag|ward)\s*(no\.?)?\s*/i, '');
  v = v.trim().replace(/^0+/, '');
  return v === '' ? '0' : v;
}

export function getZoneForWard(wardName?: string | number): string {
  const cleanWard = cleanWardName(wardName);
  if (WARD_TO_ZONE_MAP[cleanWard]) return WARD_TO_ZONE_MAP[cleanWard];
  const digitsOnly = String(wardName || '').replace(/\D+/g, '').replace(/^0+/, '');
  if (digitsOnly && WARD_TO_ZONE_MAP[digitsOnly]) return WARD_TO_ZONE_MAP[digitsOnly];
  return 'Unknown Zone';
}

export function isPointInPolygon(point: [number, number], polygon: [number, number][]): boolean {
  const [x, y] = point;
  let inside = false;
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
    const [xi, yi] = polygon[i];
    const [xj, yj] = polygon[j];
    const intersect = (yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi;
    if (intersect) inside = !inside;
  }
  return inside;
}

/**
 * Detects Prabhag No. and Zone from lat/lng using loaded GeoJSON (nmc_wards_full.geojson or nmc_wards_simplified.geojson)
 */
export function detectWardFromCoordinates(
  lat: number,
  lng: number,
  geoData: { features: any[] }
): { prabhagNo: string; zone: string } | null {
  if (!lat || !lng || isNaN(lat) || isNaN(lng) || !geoData?.features) return null;

  for (const feature of geoData.features) {
    if (!feature.geometry || !feature.properties) continue;
    const geomType = feature.geometry.type;
    const coords = feature.geometry.coordinates;

    let hit = false;
    if (geomType === 'Polygon') {
      for (const ring of coords) {
        if (isPointInPolygon([lng, lat], ring)) {
          hit = true;
          break;
        }
      }
    } else if (geomType === 'MultiPolygon') {
      for (const poly of coords) {
        for (const ring of poly) {
          if (isPointInPolygon([lng, lat], ring)) {
            hit = true;
            break;
          }
        }
        if (hit) break;
      }
    }

    if (hit) {
      const prabhagNo = cleanWardName(feature.properties.name);
      return {
        prabhagNo,
        zone: feature.properties.zoneFullName || getZoneForWard(prabhagNo),
      };
    }
  }

  return null;
}
