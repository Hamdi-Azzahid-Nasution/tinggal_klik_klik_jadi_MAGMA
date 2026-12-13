import type { Airport, Place, Volcano, Wind } from '../types';
import places from '../data/places.json';
import airports from '../data/airports.json';
import type { BoundaryFC } from '../lib/geo';

/** SEMUA DATA DI FILE INI ADALAH DEMONSTRASI. Ganti pemanggilnya di services/index.ts saat API live siap. */
const T = '2026-12-13T10:21:00+07:00';
export const MOCK_VOLCANOES: Volcano[] = [
  { id: 'semeru', name: 'Semeru', lat: -8.108, lng: 112.922, region: 'Lumajang & Malang',
    report: { time: T, columnKm: 2.6, vona: 'ORANGE' },
    history: [{ time: T, columnKm: 2.6, vona: 'ORANGE' }] },
  { id: 'bromo', name: 'Bromo', lat: -7.942, lng: 112.953, region: 'Probolinggo, Pasuruan, Malang & Lumajang', report: null, history: [] },
  { id: 'raung', name: 'Raung', lat: -8.125, lng: 114.042, region: 'Banyuwangi, Bondowoso & Jember', report: null, history: [] },
  { id: 'ijen', name: 'Ijen', lat: -8.058, lng: 114.242, region: 'Banyuwangi & Bondowoso', report: null, history: [] },
  { id: 'kelud', name: 'Kelud', lat: -7.930, lng: 112.308, region: 'Kediri, Blitar & Malang', report: null, history: [] },
];

// angin demo per pressure level (arah ASAL, kecepatan km/jam)
const WIND: Record<string, Record<number, Wind>> = {
  semeru: { 850: { fromDeg: 250, speedKmh: 14 }, 700: { fromDeg: 270, speedKmh: 22 }, 500: { fromDeg: 285, speedKmh: 38 } },
  bromo: { 850: { fromDeg: 240, speedKmh: 12 }, 700: { fromDeg: 265, speedKmh: 20 }, 500: { fromDeg: 280, speedKmh: 35 } },
  raung: { 850: { fromDeg: 230, speedKmh: 10 }, 700: { fromDeg: 260, speedKmh: 18 }, 500: { fromDeg: 275, speedKmh: 33 } },
  ijen: { 850: { fromDeg: 225, speedKmh: 10 }, 700: { fromDeg: 255, speedKmh: 17 }, 500: { fromDeg: 270, speedKmh: 32 } },
  kelud: { 850: { fromDeg: 120, speedKmh: 11 }, 700: { fromDeg: 100, speedKmh: 19 }, 500: { fromDeg: 90, speedKmh: 34 } },
};
export const mockWind = (volcanoId: string, hpa: number): Wind | null => WIND[volcanoId]?.[hpa] ?? null;

const hash = (s: string) => [...s].reduce((a, c) => (a * 31 + c.charCodeAt(0)) >>> 0, 7);
/** PM10/PM2.5 demo: latar 18–45, naik bila dalam poligon dan dekat sumber. */
export function mockAirQuality(p: Place, distKm: number, inside: boolean) {
  if (p.noAq) return { pm10: null, pm25: null };
  const base = 18 + (hash(p.id) % 28);
  const pm10 = Math.round(base + (inside ? 230 * Math.exp(-distKm / 28) : 0));
  return { pm10, pm25: Math.round(pm10 * 0.55) };
}

export const MOCK_PLACES = places as Place[];
export const MOCK_AIRPORTS = airports as Airport[];
// referensi VONA bandara (demo): bandara terdekat dari gunung dengan laporan
export const AIRPORT_VONA_REF: Record<string, string> = { MLG: 'Semeru – ORANGE', JBB: 'Semeru – ORANGE' };

export const delay = <T,>(v: T, ms = 350) => new Promise<T>((r) => setTimeout(() => r(v), ms));
export type { BoundaryFC };
