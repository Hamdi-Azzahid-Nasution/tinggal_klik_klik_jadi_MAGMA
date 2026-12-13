import { describe, expect, it } from 'vitest';
import { analyze } from './analysis';
import { pointInRing } from './geo';
import { MOCK_AIRPORTS, MOCK_PLACES, MOCK_VOLCANOES, mockAirQuality, mockWind } from '../services/mock';
import type { Scenario } from '../types';

const v = MOCK_VOLCANOES[0];
const sc: Scenario = { mode: 'demo', status: 'ok', volcano: v, columnKm: 2.6, wind: mockWind('semeru', 700), time: v.report!.time };
const an = analyze(sc, MOCK_PLACES, MOCK_AIRPORTS, mockAirQuality)!;

describe('analysis with Semeru demo (AC-05, AC-06)', () => {
  it('uses 700 hPa and moves toward 90°', () => {
    expect(an.pressureHpa).toBe(700);
    expect(an.moveToDeg).toBe(90);
  });
  it('polygons are nested +1 ⊂ +2 ⊂ +3', () => {
    // geser tiap titik 2% ke arah titik dalam (tengah sumbu) agar tidak tepat di tepi
    const inner = (a: 1 | 2, b: 2 | 3) => {
      const ring = an.polygons[a], tip = ring[Math.floor(ring.length / 2)];
      const c = [(v.lat + tip[0]) / 2, (v.lng + tip[1]) / 2];
      return ring.slice(1, -1).every((p) => pointInRing(c[0] + 0.98 * (p[0] - c[0]), c[1] + 0.98 * (p[1] - c[1]), an.polygons[b]));
    };
    expect(inner(1, 2)).toBe(true);
    expect(inner(2, 3)).toBe(true);
  });
  it('prints summary', () => {
    const hit = an.areas.filter((a) => a.firstHorizon);
    console.log(hit.map((a) => `${a.name} ${a.level} +${a.firstHorizon}h ${a.distKm.toFixed(0)}km pm10=${a.pm10}`).join('\n'));
    console.log('airports@3h', an.airports[3].map((a) => `${a.airport.iata_code}:${a.intersects}:${a.distPlumeKm?.toFixed(0)}`).join(' '));
    expect(hit.length).toBeGreaterThan(0);
  });
  it('no wind → null', () => {
    expect(analyze({ ...sc, wind: null, status: 'no-wind' }, MOCK_PLACES, MOCK_AIRPORTS, mockAirQuality)).toBeNull();
  });
});
