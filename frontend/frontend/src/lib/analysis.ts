import type { Airport, Analysis, AreaImpact, Horizon, LatLng, Place, Scenario } from '../types';
import { classify, etaMinutes, moveToDeg, plumeLengthKm, pressureForColumn } from './rules';
import { distToRingKm, haversineKm, plumeRing, pointInRing } from './geo';

export type AqFn = (place: Place, distKm: number, insidePlume: boolean) => { pm10: number | null; pm25: number | null };
const H: Horizon[] = [1, 2, 3];

export function assessPlace(
  place: Place, sc: Scenario, polys: Record<Horizon, LatLng[]>, aq: AqFn,
): AreaImpact {
  const src: LatLng = [sc.volcano.lat, sc.volcano.lng];
  const distKm = haversineKm(src, [place.lat, place.lng]);
  const first = H.find((h) => pointInRing(place.lat, place.lng, polys[h])) ?? null;
  const { pm10, pm25 } = aq(place, distKm, first !== null);
  const { level, triggers } = classify(first, pm10);
  return {
    ...place, distKm, firstHorizon: first, pm10, pm25, level, triggers,
    etaMin: first && sc.wind ? etaMinutes(distKm, sc.wind.speedKmh) : null,
    incomplete: pm10 === null,
  };
}

export function analyze(sc: Scenario, places: Place[], airports: Airport[], aq: AqFn): Analysis | null {
  if (sc.status !== 'ok' || !sc.wind) return null;
  const toDeg = moveToDeg(sc.wind.fromDeg);
  const polygons = Object.fromEntries(
    H.map((h) => [h, plumeRing(sc.volcano.lat, sc.volcano.lng, toDeg, plumeLengthKm(sc.wind!.speedKmh, h))]),
  ) as Record<Horizon, LatLng[]>;
  const src: LatLng = [sc.volcano.lat, sc.volcano.lng];
  const airportImpacts = Object.fromEntries(
    H.map((h) => [h, airports.map((a) => ({
      airport: a,
      intersects: pointInRing(a.latitude, a.longitude, polygons[h]),
      distSourceKm: haversineKm(src, [a.latitude, a.longitude]),
      distPlumeKm: distToRingKm(a.latitude, a.longitude, polygons[h]),
    }))]),
  ) as Analysis['airports'];
  return {
    scenario: sc, pressureHpa: pressureForColumn(sc.columnKm), moveToDeg: toDeg, polygons,
    areas: places.map((p) => assessPlace(p, sc, polygons, aq)), airports: airportImpacts,
  };
}
