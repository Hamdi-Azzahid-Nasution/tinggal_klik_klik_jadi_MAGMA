import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import {
  formatSourceMode,
  resolveSimulationDataSourceStatus,
  resolveVolcanoFeedStatus,
} from './dataSource';
import { ScenarioProvider } from '../context/ScenarioContext';
import type { PlumeImpactResponse } from '../services/plumeImpactService';

vi.mock('../components/PlumeImpactMap', () => ({
  default: () => <div>MOCK_PLUME_MAP</div>,
}));

vi.mock('../components/AshMap', () => ({
  default: () => <div>MOCK_ASH_MAP</div>,
  DEFAULT_LAYERS: { plume: true, volcanoes: true, airports: true, boundaries: true, wind: true, areas: true },
}));

vi.mock('../context/AppContext', () => ({
  useApp: () => ({
    status: 'ready',
    volcanoes: [
      { id: 'semeru', name: 'Semeru', region: 'Jawa Timur', lat: -8.108, lng: 112.92, history: [], report: null },
    ],
    airports: [],
    places: [],
    boundaries: null,
    selectedId: 'semeru',
    selectVolcano: vi.fn(),
    horizon: 3,
    setHorizon: vi.fn(),
    scenario: null,
    analysis: null,
    loadingScenario: false,
    lastUpdated: new Date('2026-12-13T12:00:00Z'),
    refresh: vi.fn(),
    simulation: null,
    runSimulation: vi.fn(),
    exitSimulation: vi.fn(),
  }),
}));

import Layout from '../components/Layout';
import Overview from '../pages/Overview';
import MapPage from '../pages/MapPage';
import Impact from '../pages/Impact';
import Aviation from '../pages/Aviation';

function makeSimResult(volcanoSource: string, weatherSource: string): PlumeImpactResponse {
  return {
    plume: {
      volcano: {
        code: 'SMR',
        name: 'Semeru',
        latitude: -8.108,
        longitude: 112.92,
        elevation_m: 3676,
        source_mode: volcanoSource,
      },
      plume_input: {
        eruption_column_height_m_agl: 4000,
        plume_altitude_m_asl: 7676,
        pressure_level_hpa: 500,
      },
      weather_metadata: {
        weather_source_mode: weatherSource as 'mock' | 'live',
        forecast_base_timestamp: '2026-12-13T12:00:00Z',
        timezone: 'UTC',
      },
      projections: [],
      model_metadata: {
        method: 'piecewise_hourly_simple_advection',
        model_type: 'advection',
        coordinate_method: 'wgs84',
        assumptions: [],
        limitations: [],
      },
    },
    geometry: {
      volcano_code: 'SMR',
      corridor_generated: false,
      corridor_status: 'not_generated_width_not_provided',
      corridor_half_width_m: null,
      corridor_width_m: null,
      stationary_horizons: [],
      feature_collection: { type: 'FeatureCollection', features: [] },
    },
    gis_analysis: {
      status: 'skipped_width_not_provided',
      geometry_semantics: 'operational_trajectory_corridor',
      results: [],
    },
  };
}

describe('dataSource resolver and global disclosure', () => {
  it('resolves all 6 source states accurately', () => {
    // 1. Frontend demo mode
    expect(resolveSimulationDataSourceStatus({ result: null, dataMode: 'demo' }).label).toBe('DEMONSTRATION DATA');
    // 2. API simulation with backend mock
    expect(resolveSimulationDataSourceStatus({ result: makeSimResult('mock', 'mock') }).label).toBe(
      'API SIMULATION (MOCK SOURCE)',
    );
    // 3. API simulation with all sources live
    expect(resolveSimulationDataSourceStatus({ result: makeSimResult('live', 'live') }).label).toBe(
      'LIVE SIMULATION',
    );
    // 4. MAGMA live and weather mock
    expect(resolveSimulationDataSourceStatus({ result: makeSimResult('live', 'mock') }).label).toBe(
      'MIXED DATA SOURCES',
    );
    // 5. Weather unavailable
    expect(resolveSimulationDataSourceStatus({ result: makeSimResult('live', 'unavailable') }).label).toBe(
      'SOURCE UNAVAILABLE',
    );
    // 6. Backend error
    expect(resolveSimulationDataSourceStatus({ result: null, hasError: true }).label).toBe('SOURCE UNAVAILABLE');
    // 7. Source metadata unavailable
    expect(resolveSimulationDataSourceStatus({ result: makeSimResult('', '') }).label).toBe('SOURCE NOT VERIFIED');
    expect(resolveSimulationDataSourceStatus({ result: null, dataMode: 'api' }).label).toBe('SOURCE NOT VERIFIED');
  });

  it('resolves volcano feed status and formatSourceMode without faking LIVE', () => {
    expect(resolveVolcanoFeedStatus({ sourceMode: 'live' }).label).toBe('LIVE DATA');
    expect(resolveVolcanoFeedStatus({ sourceMode: 'mock' }).label).toBe('API SIMULATION (MOCK SOURCE)');
    expect(resolveVolcanoFeedStatus({ hasError: true }).label).toBe('SOURCE UNAVAILABLE');
    expect(resolveVolcanoFeedStatus({ sourceMode: null }).label).toBe('SOURCE NOT VERIFIED');

    expect(formatSourceMode('live')).toBe('LIVE');
    expect(formatSourceMode('mock')).toBe('MOCK');
    expect(formatSourceMode('snapshot')).toBe('SNAPSHOT');
    expect(formatSourceMode('unavailable')).toBe('UNAVAILABLE');
    expect(formatSourceMode(undefined)).toBe('UNKNOWN');

    expect(resolveVolcanoFeedStatus({ sourceMode: 'snapshot' }).label).toBe('OFFLINE SNAPSHOT');
    expect(resolveSimulationDataSourceStatus({ result: makeSimResult('snapshot', 'mock') }).label).toBe(
      'OFFLINE SNAPSHOT',
    );
  });

  it('displays OFFLINE SNAPSHOT across pages when volcano comes from snapshot and weather is mock', () => {
    const html = renderToStaticMarkup(
      <ScenarioProvider
        initialState={{
          activeVolcano: { code: 'SMR', name: 'Semeru', province: 'Jawa Timur', source_mode: 'snapshot' },
          simulationResult: makeSimResult('snapshot', 'mock'),
          dataMode: 'api',
        }}
      >
        <MemoryRouter>
          <Layout />
          <Overview />
          <MapPage />
          <Impact />
          <Aviation />
        </MemoryRouter>
      </ScenarioProvider>,
    );

    expect(html).toContain('OFFLINE SNAPSHOT');
    expect(html).not.toContain('LIVE SIMULATION');
    expect(html).not.toContain('API SIMULATION (MOCK SOURCE)');
  });

  it('keeps consistent MIXED DATA SOURCES disclosure across all pages without showing LIVE SIMULATION', () => {
    const html = renderToStaticMarkup(
      <ScenarioProvider
        initialState={{
          activeVolcano: { code: 'SMR', name: 'Semeru', province: 'Jawa Timur' },
          simulationResult: makeSimResult('live', 'mock'),
          dataMode: 'api',
        }}
      >
        <MemoryRouter>
          <Layout />
          <Overview />
          <MapPage />
          <Impact />
          <Aviation />
        </MemoryRouter>
      </ScenarioProvider>,
    );

    expect(html).toContain('MIXED DATA SOURCES');
    expect(html).not.toContain('LIVE SIMULATION');
  });

  it('never displays LIVE SIMULATION when backend uses mock sources', () => {
    const html = renderToStaticMarkup(
      <ScenarioProvider
        initialState={{
          activeVolcano: { code: 'SMR', name: 'Semeru', province: 'Jawa Timur' },
          simulationResult: makeSimResult('mock', 'mock'),
          dataMode: 'api',
        }}
      >
        <MemoryRouter>
          <Layout />
          <Overview />
          <MapPage />
          <Impact />
          <Aviation />
        </MemoryRouter>
      </ScenarioProvider>,
    );

    expect(html).toContain('API SIMULATION (MOCK SOURCE)');
    expect(html).not.toContain('LIVE SIMULATION');
  });
});
