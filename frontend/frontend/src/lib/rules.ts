import type { Horizon, Level } from '../types';

/** Aturan proyek (bukan standar resmi). Lihat dokumen Bagian 6. */
export function pressureForColumn(km: number): 850 | 700 | 500 {
  if (km < 2) return 850;
  if (km <= 5) return 700; // A1/A2: 2–5 km → 700 hPa (asumsi prototipe, perlu konfirmasi PVMBG/BMKG)
  return 500;
}
export const moveToDeg = (fromDeg: number) => (((fromDeg + 180) % 360) + 360) % 360;
export const plumeLengthKm = (speedKmh: number, hours: Horizon) => Math.max(8, speedKmh * hours);
export const etaMinutes = (distKm: number, speedKmh: number) =>
  speedKmh > 0 ? (distKm / speedKmh) * 60 : null; // A7: satuan menit, angin 0 → null

const DIRS = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'];
export const compassLabel = (deg: number) => DIRS[Math.round((((deg % 360) + 360) % 360) / 45) % 8];

const RANK: Record<Level, number> = { HIGH: 4, MEDIUM: 3, LOW: 2, UNKNOWN: 1, NONE: 0 };

/** A3: ambil level tertinggi dari semua kondisi; A4: PM10 berdiri sendiri; A5: +3 jam tanpa PM10 → UNKNOWN */
export function classify(first: Horizon | null, pm10: number | null): { level: Level; triggers: string[] } {
  const hits: { level: Level; why: string }[] = [];
  if (first === 1) hits.push({ level: 'HIGH', why: 'Inside the +1 hour estimate' });
  if (first === 2) hits.push({ level: 'MEDIUM', why: 'Inside the +2 hour estimate' });
  if (first === 3) {
    if (pm10 === null) hits.push({ level: 'UNKNOWN', why: 'Inside +3 hour estimate, PM10 unavailable' });
    else if (pm10 <= 50) hits.push({ level: 'LOW', why: 'Inside +3 hour estimate, PM10 ≤ 50' });
  }
  if (pm10 !== null) {
    if (pm10 > 150) hits.push({ level: 'HIGH', why: `PM10 ${pm10} > 150 µg/m³` });
    else if (pm10 >= 51) hits.push({ level: 'MEDIUM', why: `PM10 ${pm10} within 51–150 µg/m³` });
  }
  if (!hits.length) return { level: 'NONE', triggers: [] };
  const top = hits.reduce((a, b) => (RANK[b.level] > RANK[a.level] ? b : a));
  return { level: top.level, triggers: hits.filter((h) => h.level === top.level || h === top).map((h) => h.why) };
}

export const LEVEL_META: Record<Level, { symbol: string; label: string; cls: string; hex: string }> = {
  HIGH: { symbol: '▲', label: 'HIGH', cls: 'bg-red-50 text-red-700 ring-red-200', hex: '#DC2626' },
  MEDIUM: { symbol: '◆', label: 'MEDIUM', cls: 'bg-amber-50 text-amber-700 ring-amber-200', hex: '#F59E0B' },
  LOW: { symbol: '●', label: 'LOW', cls: 'bg-green-50 text-green-700 ring-green-200', hex: '#16A34A' },
  UNKNOWN: { symbol: '?', label: 'UNKNOWN', cls: 'bg-slate-100 text-slate-600 ring-slate-300', hex: '#64748B' },
  NONE: { symbol: '–', label: 'OUTSIDE MODEL', cls: 'bg-slate-50 text-slate-500 ring-slate-200', hex: '#94A3B8' },
};
export const levelRank = (l: Level) => RANK[l];

/** Panduan kesehatan (Bahasa Indonesia) */
export const MITIGATION: Record<Level, string[]> = {
  HIGH: [
    'Gunakan masker N95/KN95 bila harus berada di luar ruangan.',
    'Tutup pintu dan ventilasi; rapatkan celah udara.',
    'Hindari aktivitas di luar ruangan.',
    'Hindari berkendara selama abu masih turun.',
  ],
  MEDIUM: [
    'Gunakan masker medis dan pelindung mata saat di luar ruangan.',
    'Lindungi sumber air bersih dan makanan dari paparan abu.',
    'Siapkan jalur evakuasi bila diinstruksikan oleh BPBD/PVMBG.',
  ],
  LOW: [
    'Pantau perubahan arah angin dan informasi dari PVMBG/BPBD.',
    'Tetap waspada; kondisi dapat berubah sewaktu-waktu.',
  ],
  UNKNOWN: ['Data tidak lengkap. Ikuti informasi resmi dari PVMBG dan BPBD setempat.'],
  NONE: ['Lokasi berada di luar area estimasi model. Ini bukan jaminan aman; tetap pantau informasi resmi PVMBG/BPBD.'],
};
