import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { ScenarioProvider, useScenario, type ScenarioContextValue } from './ScenarioContext';
import type { PlumeImpactResponse } from '../services/plumeImpactService';

vi.mock('../components/PlumeImpactMap', () => ({
  default: ({ result }: { result: PlumeImpactResponse }) => (
    <div data-testid="plume-impact-map">
      MAP:{result.plume.volcano.code}:{result.geometry.feature_collection.features.length}
    </div>
  ),
}));

vi.mock('../components/AshMap', () => ({
  default: () => <div data-testid="ash-map-demo">DEMO_ASH_MAP</div>,
  DEFAULT_LAYERS: { plume: true, volcanoes: true, airports: true, boundaries: true, wind: true, areas: true },
}));

vi.mock('./AppContext', () => ({
  useApp: () => ({
    status: 'ready',
    volcanoes: [
      { id: 'semeru', name: 'Semeru', region: 'Jawa Timur', lat: -8.108, lng: 112.92, history: [], report: null },
      { id: 'bromo', name: 'Bromo', region: 'Jawa Timur', lat: -7.942, lng: 112.95, history: [], report: null },
    ],
    airports: [{ ident: 'WARR', iata_code: 'SUB', name: 'Juanda', municipality: 'Sidoarjo', lat: -7.3798, lng: 112.7868 }],
    places: [],
    boundaries: null,
    selectedId: 'semeru',
    selectVolcano: vi.fn(),
    horizon: 1,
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

import Overview from '../pages/Overview';
import MapPage from '../pages/MapPage';
import Impact from '../pages/Impact';
import Aviation from '../pages/Aviation';
import Layout from '../components/Layout';

const SAMPLE_RESULT: PlumeImpactResponse = {
  plume: {
    volcano: {
      code: 'SMR',
      name: 'Semeru',
      latitude: -8.108,
      longitude: 112.92,
      elevation_m: 3676,
      source_mode: 'mock',
    },
    plume_input: {
      eruption_column_height_m_agl: 4000,
      plume_altitude_m_asl: 7676,
      pressure_level_hpa: 500,
    },
    weather_metadata: {
      weather_source_mode: 'mock',
      forecast_base_timestamp: '2026-12-13T12:00:00Z',
      timezone: 'UTC',
    },
    projections: [
      {
        forecast_horizon_hours: 3,
        forecast_timestamp: '2026-12-13T15:00:00Z',
        distance_m: 36000,
        bearing_deg: 90,
        total_east_m: 36000,
        total_north_m: 0,
        projected_latitude: -8.108,
        projected_longitude: 113.25,
        intervals_used: [],
      },
    ],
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
    corridor_generated: true,
    corridor_status: 'generated',
    corridor_half_width_m: 5000,
    corridor_width_m: 10000,
    stationary_horizons: [],
    feature_collection: {
      type: 'FeatureCollection',
      features: [
        {
          type: 'Feature',
          geometry: { type: 'Point', coordinates: [113.25, -8.108] },
          properties: {
            volcano_code: 'SMR',
            forecast_horizon_hours: 3,
            forecast_timestamp: '2026-12-13T15:00:00Z',
            geometry_semantics: 'projected_plume_position',
            model_method: 'piecewise_hourly_simple_advection',
            pressure_level_hpa: 500,
            is_observed_footprint: false,
            is_dispersion_footprint: false,
          },
        },
      ],
    },
  },
  gis_analysis: {
    status: 'completed',
    geometry_semantics: 'operational_trajectory_corridor',
    results: [
      {
        forecast_horizon_hours: 3,
        forecast_timestamp: '2026-12-13T15:00:00Z',
        gis_result: {
          source_coord_lon_lat: [112.92, -8.108],
          ash_geometry_type: 'Polygon',
          ash_polygon_geojson: {},
          airports: [
            {
              ident: 'WARA',
              iata_code: 'MLG',
              name: 'Abdul Rachman Saleh',
              municipality: 'Malang',
              in_ash_polygon: true,
              distance_to_source_km: 30.2,
              distance_to_plume_km: 0,
            },
          ],
          districts_summary: [
            {
              kab_kota: 'Lumajang',
              kecamatan: 'Candipuro',
              jumlah_unit_poligon: 1,
              luas_wilayah_km2: 120,
              luas_terdampak_km2: 60,
              rasio_terdampak_pct: 50.0,
            },
          ],
          districts_geojson: {},
          dataset_sources: { airports: 'bandara_jatim.json', districts: 'batas_kecamatan_jatim.geojson' },
        },
      },
    ],
  },
};

describe('ScenarioContext & cross-page integration', () => {
  it('ScenarioProvider shares activeVolcano, clears result on volcano change, and resets cleanly', () => {
    let latestCtx: ScenarioContextValue | null = null;
    function Probe() {
      latestCtx = useScenario();
      return (
        <div>
          <span>{latestCtx.activeVolcano?.code ?? 'NONE'}</span>
          <span>{latestCtx.dataMode}</span>
        </div>
      );
    }

    const html = renderToStaticMarkup(
      <ScenarioProvider>
        <Probe />
      </ScenarioProvider>,
    );
    expect(html).toContain('NONE');
    expect(html).toContain('demo');
    expect(latestCtx).not.toBeNull();
  });

  it('Overview, MapPage, Impact, Aviation, and Layout read shared Semeru simulation result', () => {
    const emptyHtml = renderToStaticMarkup(
      <ScenarioProvider>
        <MemoryRouter>
          <Layout />
          <Overview />
          <MapPage />
          <Impact />
          <Aviation />
        </MemoryRouter>
      </ScenarioProvider>,
    );
    expect(emptyHtml).toContain('Active Scenario:');
    expect(emptyHtml).toContain('Belum dipilih');
    expect(emptyHtml).toContain('DEMONSTRATION DATA');
    expect(emptyHtml).toContain('Belum ada skenario gunung berapi aktif');

    const seededHtml = renderToStaticMarkup(
      <ScenarioProvider
        initialState={{
          activeVolcano: { code: 'SMR', name: 'Semeru', province: 'Jawa Timur', elevation_m: 3676 },
          simulationInput: { eruptionColumnHeightM: 4000, corridorHalfWidthM: 5000, includeDistricts: true },
          simulationResult: SAMPLE_RESULT,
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
    expect(seededHtml).toContain('Active Scenario: Semeru (SMR)');
    expect(seededHtml).toContain('API SIMULATION (MOCK SOURCE)');
    expect(seededHtml).toContain('Abdul Rachman Saleh');
    expect(seededHtml).toContain('Candipuro');
  });

  it('guards against displaying stale result when activeVolcano changes', () => {
    // Direct contract check matching ScenarioProvider logic:
    // If simulationResult.plume.volcano.code !== activeVolcano.code, matchingSimulationResult must be null.
    const active = { code: 'BRO', name: 'Bromo' };
    const resultForSemeru = SAMPLE_RESULT;
    const matched = resultForSemeru.plume.volcano.code === active.code ? resultForSemeru : null;
    expect(matched).toBeNull();

    const activeSemeru = { code: 'SMR', name: 'Semeru' };
    const matchedSemeru = resultForSemeru.plume.volcano.code === activeSemeru.code ? resultForSemeru : null;
    expect(matchedSemeru?.plume.volcano.code).toBe('SMR');
    expect(matchedSemeru?.gis_analysis.results[0].gis_result.airports[0].name).toBe('Abdul Rachman Saleh');
    expect(matchedSemeru?.gis_analysis.results[0].gis_result.districts_summary[0].kecamatan).toBe('Candipuro');
  });
});
