import type { Airport, Place, Volcano, Wind } from '../types';
import type { BoundaryFC } from '../lib/geo';
import { pressureForColumn } from '../lib/rules';
import { AIRPORT_VONA_REF, MOCK_AIRPORTS, MOCK_PLACES, MOCK_VOLCANOES, delay, mockAirQuality, mockWind } from './mock';

/**
 * Lapisan layanan. Saat backend FastAPI siap, ganti isi fungsi (bukan tanda tangannya):
 *   GET /volcanoes · GET /dispersion?volcano=&horizon= · GET /airports · POST /simulation
 */
export const DATA_SOURCE = { mode: 'demo' as const, label: 'Not Connected (Mock Service)' };

export const volcanoService = { list: (): Promise<Volcano[]> => delay(MOCK_VOLCANOES) };
export const airportService = {
  list: (): Promise<Airport[]> => delay(MOCK_AIRPORTS),
  vonaRef: (iata: string | null) => (iata ? AIRPORT_VONA_REF[iata] ?? null : null),
};
export const weatherService = {
  getWind: (v: Volcano, columnKm: number): Promise<Wind | null> => delay(mockWind(v.id, pressureForColumn(columnKm)), 250),
};
export const airQualityService = { get: mockAirQuality };
export const regionService = {
  places: (): Promise<Place[]> => delay(MOCK_PLACES, 150),
  boundaries: async (): Promise<BoundaryFC | null> => {
    try {
      const r = await fetch(`${import.meta.env.BASE_URL}data/jatim-kabkota.geojson`);
      return r.ok ? await r.json() : null;
    } catch {
      return null;
    }
  },
};

export interface SimParams { volcanoId: string; columnKm: number; windFromDeg: number; windSpeedKmh: number; hours: 1 | 2 | 3 }
export const simulationService = {
  validate(p: Partial<Record<keyof SimParams, number | string>>): string[] {
    const e: string[] = [];
    const col = Number(p.columnKm), dir = Number(p.windFromDeg), spd = Number(p.windSpeedKmh);
    if (!isFinite(col) || col < 0.1 || col > 20) e.push('Ash column height must be between 0.1 and 20 km.');
    if (!isFinite(dir) || dir < 0 || dir > 360) e.push('Wind direction must be between 0° and 360°.');
    if (!isFinite(spd) || spd < 0 || spd > 200) e.push('Wind speed must be between 0 and 200 km/h.');
    return e;
  },
};
