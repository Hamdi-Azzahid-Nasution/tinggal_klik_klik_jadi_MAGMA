export type Horizon = 1 | 2 | 3;
export type Level = 'HIGH' | 'MEDIUM' | 'LOW' | 'UNKNOWN' | 'NONE';
export type DataMode = 'demo' | 'simulation';
export type LatLng = [number, number];

export interface EruptionReport {
  time: string; // ISO
  columnKm: number;
  vona: string | null;
}
export interface Volcano {
  id: string;
  name: string;
  lat: number;
  lng: number;
  region: string;
  report: EruptionReport | null;
  history: EruptionReport[];
}
export interface Wind {
  fromDeg: number; // arah ASAL angin
  speedKmh: number;
}
export interface Airport {
  ident: string;
  iata_code: string | null;
  name: string;
  municipality: string;
  latitude: number;
  longitude: number;
}
export interface Place {
  id: string;
  name: string;
  kabupaten: string;
  lat: number;
  lng: number;
  noAq?: boolean; // demo: simulasi data kualitas udara tidak tersedia
}
export interface Scenario {
  mode: DataMode;
  status: 'ok' | 'no-report' | 'no-wind';
  volcano: Volcano;
  columnKm: number;
  wind: Wind | null;
  time: string | null;
}
export interface AreaImpact extends Place {
  distKm: number;
  firstHorizon: Horizon | null;
  pm10: number | null;
  pm25: number | null;
  level: Level;
  triggers: string[];
  etaMin: number | null;
  incomplete: boolean;
}
export interface AirportImpact {
  airport: Airport;
  intersects: boolean | null; // null = tidak diketahui
  distSourceKm: number;
  distPlumeKm: number | null;
}
export interface Analysis {
  scenario: Scenario;
  pressureHpa: 850 | 700 | 500;
  moveToDeg: number;
  polygons: Record<Horizon, LatLng[]>;
  areas: AreaImpact[]; // semua wilayah (termasuk NONE)
  airports: Record<Horizon, AirportImpact[]>;
}
