import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import type { Airport, Analysis, Horizon, Place, Scenario, Volcano } from '../types';
import type { BoundaryFC } from '../lib/geo';
import { analyze } from '../lib/analysis';
import { airportService, airQualityService, regionService, simulationService, volcanoService, weatherService, type SimParams } from '../services';

interface Ctx {
  status: 'loading' | 'ready' | 'error';
  volcanoes: Volcano[]; airports: Airport[]; places: Place[]; boundaries: BoundaryFC | null;
  selectedId: string; selectVolcano: (id: string) => void;
  horizon: Horizon; setHorizon: (h: Horizon) => void;
  scenario: Scenario | null; analysis: Analysis | null; loadingScenario: boolean;
  lastUpdated: Date | null; refresh: () => void;
  simulation: Scenario | null; runSimulation: (p: SimParams) => void; exitSimulation: () => void;
}
const C = createContext<Ctx | null>(null);
export const useApp = () => {
  const c = useContext(C);
  if (!c) throw new Error('useApp outside provider');
  return c;
};

export function AppProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<Ctx['status']>('loading');
  const [volcanoes, setVolcanoes] = useState<Volcano[]>([]);
  const [airports, setAirports] = useState<Airport[]>([]);
  const [places, setPlaces] = useState<Place[]>([]);
  const [boundaries, setBoundaries] = useState<BoundaryFC | null>(null);
  const [selectedId, setSelectedId] = useState('');
  const [horizon, setHorizon] = useState<Horizon>(1);
  const [demo, setDemo] = useState<Scenario | null>(null);
  const [simulation, setSimulation] = useState<Scenario | null>(null);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    Promise.all([volcanoService.list(), airportService.list(), regionService.places(), regionService.boundaries()])
      .then(([v, a, p, b]) => {
        setVolcanoes(v); setAirports(a); setPlaces(p); setBoundaries(b);
        setSelectedId((v.find((x) => x.report) ?? v[0]).id);
        setLastUpdated(new Date()); setStatus('ready');
      })
      .catch(() => setStatus('error'));
  }, []);

  const volcano = volcanoes.find((v) => v.id === selectedId);
  useEffect(() => {
    if (!volcano) return;
    let off = false;
    setDemo(null);
    if (!volcano.report) {
      setDemo({ mode: 'demo', status: 'no-report', volcano, columnKm: 0, wind: null, time: null });
      return;
    }
    weatherService.getWind(volcano, volcano.report.columnKm).then((wind) => {
      if (!off) setDemo({ mode: 'demo', status: wind ? 'ok' : 'no-wind', volcano, columnKm: volcano.report!.columnKm, wind, time: volcano.report!.time });
    });
    return () => { off = true; };
  }, [volcano, tick]);

  const scenario = simulation ?? demo;
  const analysis = useMemo(
    () => (scenario ? analyze(scenario, places, airports, airQualityService.get) : null),
    [scenario, places, airports],
  );

  const runSimulation = useCallback((p: SimParams) => {
    if (simulationService.validate(p).length) return;
    const v = volcanoes.find((x) => x.id === p.volcanoId)!;
    setSimulation({ mode: 'simulation', status: 'ok', volcano: v, columnKm: p.columnKm, time: new Date().toISOString(),
      wind: { fromDeg: p.windFromDeg % 360, speedKmh: p.windSpeedKmh } });
    setSelectedId(v.id); setHorizon(p.hours);
  }, [volcanoes]);

  const value: Ctx = {
    status, volcanoes, airports, places, boundaries, selectedId, selectVolcano: setSelectedId,
    horizon, setHorizon, scenario, analysis, loadingScenario: !scenario, lastUpdated,
    refresh: () => { setTick((t) => t + 1); setLastUpdated(new Date()); },
    simulation, runSimulation, exitSimulation: () => setSimulation(null),
  };
  return <C.Provider value={value}>{children}</C.Provider>;
}
