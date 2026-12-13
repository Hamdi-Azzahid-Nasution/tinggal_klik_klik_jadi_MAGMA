import type { PlumeImpactResponse } from '../services/plumeImpactService';

export type DataSourceStatusKey =
  | 'frontend_demo'
  | 'offline_snapshot'
  | 'api_mock'
  | 'api_live'
  | 'api_mixed'
  | 'unavailable'
  | 'unverified';

export interface DataSourceMeta {
  key: DataSourceStatusKey;
  label: string;
  badgeClass: string;
}

const STATUS_MAP: Record<DataSourceStatusKey, DataSourceMeta> = {
  frontend_demo: {
    key: 'frontend_demo',
    label: 'DEMONSTRATION DATA',
    badgeClass: 'bg-amber-100 text-amber-800',
  },
  offline_snapshot: {
    key: 'offline_snapshot',
    label: 'OFFLINE SNAPSHOT',
    badgeClass: 'bg-orange-100 text-orange-800',
  },
  api_mock: {
    key: 'api_mock',
    label: 'API SIMULATION (MOCK SOURCE)',
    badgeClass: 'bg-teal-100 text-teal-800',
  },
  api_live: {
    key: 'api_live',
    label: 'LIVE SIMULATION',
    badgeClass: 'bg-emerald-100 text-emerald-800',
  },
  api_mixed: {
    key: 'api_mixed',
    label: 'MIXED DATA SOURCES',
    badgeClass: 'bg-sky-100 text-sky-800',
  },
  unavailable: {
    key: 'unavailable',
    label: 'SOURCE UNAVAILABLE',
    badgeClass: 'bg-red-100 text-red-700',
  },
  unverified: {
    key: 'unverified',
    label: 'SOURCE NOT VERIFIED',
    badgeClass: 'bg-slate-200 text-slate-700',
  },
};

export function getDataSourceMeta(key: DataSourceStatusKey): DataSourceMeta {
  return STATUS_MAP[key];
}

export function formatSourceMode(mode?: string | null): 'LIVE' | 'MOCK' | 'SNAPSHOT' | 'UNAVAILABLE' | 'UNKNOWN' {
  if (mode === 'live') return 'LIVE';
  if (mode === 'mock') return 'MOCK';
  if (mode === 'snapshot') return 'SNAPSHOT';
  if (mode === 'unavailable') return 'UNAVAILABLE';
  return 'UNKNOWN';
}

export function resolveSimulationDataSourceStatus(opts: {
  result: PlumeImpactResponse | null | undefined;
  hasError?: boolean;
  dataMode?: 'demo' | 'api';
}): DataSourceMeta {
  if (opts.hasError) {
    return STATUS_MAP.unavailable;
  }
  const result = opts.result;
  if (!result) {
    return opts.dataMode === 'api' ? STATUS_MAP.unverified : STATUS_MAP.frontend_demo;
  }

  const volcanoMode: string | undefined = result.plume?.volcano?.source_mode;
  const weatherMode: string | undefined = result.plume?.weather_metadata?.weather_source_mode;

  if (volcanoMode === 'unavailable' || weatherMode === 'unavailable') {
    return STATUS_MAP.unavailable;
  }
  if (volcanoMode === 'snapshot') {
    return STATUS_MAP.offline_snapshot;
  }
  if (volcanoMode === 'live' && weatherMode === 'live') {
    return STATUS_MAP.api_live;
  }
  if (volcanoMode === 'live' || weatherMode === 'live') {
    return STATUS_MAP.api_mixed;
  }
  if (volcanoMode === 'mock' && weatherMode === 'mock') {
    return STATUS_MAP.api_mock;
  }
  return STATUS_MAP.unverified;
}

export function resolveVolcanoFeedStatus(opts: {
  sourceMode?: string | null;
  hasError?: boolean;
  isDemo?: boolean;
}): DataSourceMeta {
  if (opts.hasError) return STATUS_MAP.unavailable;
  if (opts.isDemo) return STATUS_MAP.frontend_demo;
  if (opts.sourceMode === 'live') {
    return {
      key: 'api_live',
      label: 'LIVE DATA',
      badgeClass: 'bg-emerald-100 text-emerald-800',
    };
  }
  if (opts.sourceMode === 'snapshot') return STATUS_MAP.offline_snapshot;
  if (opts.sourceMode === 'mock') return STATUS_MAP.api_mock;
  return STATUS_MAP.unverified;
}
