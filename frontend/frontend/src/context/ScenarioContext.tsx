import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react';
import type { PlumeImpactResponse } from '../services/plumeImpactService';

export interface ScenarioVolcano {
  code: string;
  name: string;
  province?: string | null;
  latitude?: number;
  longitude?: number;
  elevation_m?: number;
  source_mode?: string;
}

export interface ScenarioSimulationInput {
  eruptionColumnHeightM: number | null;
  corridorHalfWidthM: number | null;
  includeDistricts: boolean;
}

export interface ScenarioState {
  activeVolcano: ScenarioVolcano | null;
  simulationInput: ScenarioSimulationInput | null;
  simulationResult: PlumeImpactResponse | null;
  dataMode: 'demo' | 'api';
}

export interface ScenarioContextValue extends ScenarioState {
  matchingSimulationResult: PlumeImpactResponse | null;
  setActiveVolcano: (volcano: ScenarioVolcano | null) => void;
  setSimulationInput: (input: ScenarioSimulationInput | null) => void;
  setSimulationResult: (result: PlumeImpactResponse | null) => void;
  clearSimulationResult: () => void;
  resetScenario: () => void;
}

const ScenarioCtx = createContext<ScenarioContextValue | null>(null);

export function useScenario(): ScenarioContextValue {
  const ctx = useContext(ScenarioCtx);
  if (!ctx) {
    throw new Error('useScenario must be used within a ScenarioProvider');
  }
  return ctx;
}

export function ScenarioProvider({
  children,
  initialState,
}: {
  children: ReactNode;
  initialState?: Partial<ScenarioState>;
}) {
  const [activeVolcano, setActiveVolcanoState] = useState<ScenarioVolcano | null>(
    initialState?.activeVolcano ?? null,
  );
  const [simulationInput, setSimulationInputState] = useState<ScenarioSimulationInput | null>(
    initialState?.simulationInput ?? null,
  );
  const [simulationResult, setSimulationResultState] = useState<PlumeImpactResponse | null>(
    initialState?.simulationResult ?? null,
  );
  const [dataMode, setDataMode] = useState<'demo' | 'api'>(initialState?.dataMode ?? 'demo');

  const setActiveVolcano = useCallback((volcano: ScenarioVolcano | null) => {
    setActiveVolcanoState((prev) => {
      const prevCode = prev?.code ?? null;
      const nextCode = volcano?.code ?? null;
      if (prevCode !== nextCode) {
        // Kebijakan aman: bersihkan hasil simulasi gunung lama saat gunung aktif berubah
        setSimulationResultState(null);
        setDataMode('demo');
      }
      return volcano;
    });
  }, []);

  const setSimulationInput = useCallback((input: ScenarioSimulationInput | null) => {
    setSimulationInputState(input);
  }, []);

  const setSimulationResult = useCallback((result: PlumeImpactResponse | null) => {
    setSimulationResultState(result);
    if (result) {
      const v = result.plume.volcano;
      setActiveVolcanoState((prev) => ({
        code: v.code,
        name: v.name,
        province: prev?.code === v.code ? prev.province : null,
        latitude: v.latitude,
        longitude: v.longitude,
        elevation_m: v.elevation_m,
        source_mode: v.source_mode,
      }));
      setDataMode('api');
    } else {
      setDataMode('demo');
    }
  }, []);

  const clearSimulationResult = useCallback(() => {
    setSimulationResultState(null);
    setDataMode('demo');
  }, []);

  const resetScenario = useCallback(() => {
    setActiveVolcanoState(null);
    setSimulationInputState(null);
    setSimulationResultState(null);
    setDataMode('demo');
  }, []);

  const matchingSimulationResult = useMemo(() => {
    if (!simulationResult || !activeVolcano) return null;
    return simulationResult.plume.volcano.code === activeVolcano.code ? simulationResult : null;
  }, [simulationResult, activeVolcano]);

  const value: ScenarioContextValue = useMemo(
    () => ({
      activeVolcano,
      simulationInput,
      simulationResult,
      dataMode,
      matchingSimulationResult,
      setActiveVolcano,
      setSimulationInput,
      setSimulationResult,
      clearSimulationResult,
      resetScenario,
    }),
    [
      activeVolcano,
      simulationInput,
      simulationResult,
      dataMode,
      matchingSimulationResult,
      setActiveVolcano,
      setSimulationInput,
      setSimulationResult,
      clearSimulationResult,
      resetScenario,
    ],
  );

  return <ScenarioCtx.Provider value={value}>{children}</ScenarioCtx.Provider>;
}
