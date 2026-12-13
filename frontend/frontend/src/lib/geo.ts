import type { LatLng } from '../types';

const R = 6371;
export const toRad = (d: number) => (d * Math.PI) / 180;
export const toDeg = (r: number) => (r * 180) / Math.PI;

export function destination(lat: number, lng: number, bearingDeg: number, distKm: number): LatLng {
  const b = toRad(bearingDeg), d = distKm / R, la1 = toRad(lat), lo1 = toRad(lng);
  const la2 = Math.asin(Math.sin(la1) * Math.cos(d) + Math.cos(la1) * Math.sin(d) * Math.cos(b));
  const lo2 = lo1 + Math.atan2(Math.sin(b) * Math.sin(d) * Math.cos(la1), Math.cos(d) - Math.sin(la1) * Math.sin(la2));
  return [toDeg(la2), toDeg(lo2)];
}

export function haversineKm(a: LatLng, b: LatLng): number {
  const dLa = toRad(b[0] - a[0]), dLo = toRad(b[1] - a[1]);
  const h = Math.sin(dLa / 2) ** 2 + Math.cos(toRad(a[0])) * Math.cos(toRad(b[0])) * Math.sin(dLo / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}

/** Poligon tetesan: lebar setengah maksimum = 34% panjang. Ring [lat,lng]. */
export function plumeRing(lat: number, lng: number, bearing: number, lengthKm: number, n = 48): LatLng[] {
  const maxW = 0.34 * lengthKm;
  const side = (sign: 1 | -1, t: number): LatLng => {
    // Tetesan: runcing di sumber (sin), membulat di ujung (elips). Cekung di semua titik, sehingga
    // bentuk "star-shaped" terhadap sumber dan poligon +1 ⊂ +2 ⊂ +3 (ambiguitas A6) terjamin.
    const T0 = 0.6;
    const w = t <= T0 ? maxW * Math.sin((Math.PI / 2) * (t / T0)) : maxW * Math.sqrt(Math.max(0, 1 - ((t - T0) / (1 - T0)) ** 2));
    const c = destination(lat, lng, bearing, t * lengthKm);
    return w < 1e-6 ? c : destination(c[0], c[1], bearing + sign * 90, w);
  };
  const ring: LatLng[] = [];
  for (let i = 0; i <= n; i++) ring.push(side(-1, i / n));
  for (let i = n - 1; i >= 1; i--) ring.push(side(1, i / n));
  ring.push([lat, lng]);
  return ring;
}

export function pointInRing(lat: number, lng: number, ring: LatLng[]): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [yi, xi] = ring[i], [yj, xj] = ring[j];
    if (yi > lat !== yj > lat && lng < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

/** Jarak titik ke tepi poligon (km); 0 bila di dalam. Proyeksi datar lokal. */
export function distToRingKm(lat: number, lng: number, ring: LatLng[]): number {
  if (pointInRing(lat, lng, ring)) return 0;
  const kx = Math.cos(toRad(lat)) * 111.32, ky = 110.574;
  const P = ring.map(([a, o]) => [(o - lng) * kx, (a - lat) * ky]);
  let best = Infinity;
  for (let i = 0; i < P.length - 1; i++) {
    const [x1, y1] = P[i], [x2, y2] = P[i + 1];
    const dx = x2 - x1, dy = y2 - y1, l2 = dx * dx + dy * dy;
    const t = l2 === 0 ? 0 : Math.max(0, Math.min(1, -(x1 * dx + y1 * dy) / l2));
    best = Math.min(best, Math.hypot(x1 + t * dx, y1 + t * dy));
  }
  return best;
}

/* ---- batas wilayah (GeoJSON [lng,lat]) ---- */
type Ring = number[][];
function inRingLL(lng: number, lat: number, ring: Ring) {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i], [xj, yj] = ring[j];
    if (yi > lat !== yj > lat && lng < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}
export interface BoundaryFC {
  type: 'FeatureCollection';
  features: { properties: { NAME_2: string; TYPE_2: string }; geometry: { type: string; coordinates: any } }[];
}
export function findRegion(lat: number, lng: number, fc: BoundaryFC | null): string | null {
  if (!fc) return null;
  for (const f of fc.features) {
    const polys: Ring[][] = f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates;
    for (const poly of polys) {
      if (inRingLL(lng, lat, poly[0]) && !poly.slice(1).some((h) => inRingLL(lng, lat, h))) {
        return `${f.properties.TYPE_2 === 'Kota' ? 'Kota ' : 'Kab. '}${f.properties.NAME_2}`;
      }
    }
  }
  return null;
}
