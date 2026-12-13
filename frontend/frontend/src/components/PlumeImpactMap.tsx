import { useEffect, useMemo } from 'react';
import { CircleMarker, GeoJSON, MapContainer, Marker, Popup, TileLayer, useMap } from 'react-leaflet';
import L from 'leaflet';
import type * as GeoJSONTypes from 'geojson';
import 'leaflet/dist/leaflet.css';
import { getCartoBasemapConfig } from '../lib/basemap';
import type {
  GISAirportRecord,
  PlumeGeoJSONFeature,
  PlumeGeoJSONGeometry,
  PlumeImpactResponse,
} from '../services/plumeImpactService';

export interface PlumeMapLayers {
  positions: boolean;
  trajectory: boolean;
  corridor: boolean;
  airports: boolean;
}

interface Props {
  result: PlumeImpactResponse;
  resultId: number;
  selectedHorizon: 'all' | 1 | 2 | 3;
  layers: PlumeMapLayers;
}

const HORIZON_COLORS: Record<number, string> = {
  1: '#DC2626',
  2: '#D97706',
  3: '#2563EB',
};

const volcanoIcon = L.divIcon({
  className: '',
  iconSize: [26, 26],
  iconAnchor: [13, 20],
  html: '<svg width="26" height="26" viewBox="0 0 26 26"><path d="M13 3 L24 22 H2 Z" fill="#DC2626" stroke="#fff" stroke-width="2"/></svg>',
});

function createAirportIcon(code: string, hit: boolean): L.DivIcon {
  const wrapper = document.createElement('div');
  wrapper.style.display = 'flex';
  wrapper.style.alignItems = 'center';
  wrapper.style.gap = '3px';
  wrapper.style.background = '#fff';
  wrapper.style.border = `1.5px solid ${hit ? '#DC2626' : '#475569'}`;
  wrapper.style.borderRadius = '10px';
  wrapper.style.padding = '1px 5px';
  wrapper.style.font = '600 10px Inter,sans-serif';
  wrapper.style.color = '#0B1220';
  wrapper.style.whiteSpace = 'nowrap';
  wrapper.textContent = `✈ ${code}`;

  return L.divIcon({
    className: '',
    iconSize: [48, 20],
    iconAnchor: [24, 10],
    html: wrapper.outerHTML,
  });
}

function buildPopupElement(title: string, lines: string[]): HTMLElement {
  const container = document.createElement('div');
  container.style.fontSize = '12px';

  const strong = document.createElement('strong');
  strong.textContent = title;
  container.appendChild(strong);

  for (const line of lines) {
    container.appendChild(document.createElement('br'));
    container.appendChild(document.createTextNode(line));
  }
  return container;
}

const LAYER_ORDER: Record<PlumeGeoJSONFeature['properties']['geometry_semantics'], number> = {
  operational_trajectory_corridor: 0,
  plume_trajectory: 1,
  projected_plume_position: 2,
};

function collectGeometryLatLngs(geometry: PlumeGeoJSONGeometry, out: [number, number][]): void {
  if (geometry.type === 'Point') {
    out.push([geometry.coordinates[1], geometry.coordinates[0]]);
  } else if (geometry.type === 'LineString') {
    for (const [lon, lat] of geometry.coordinates) {
      out.push([lat, lon]);
    }
  } else if (geometry.type === 'Polygon') {
    for (const ring of geometry.coordinates) {
      for (const [lon, lat] of ring) {
        out.push([lat, lon]);
      }
    }
  } else if (geometry.type === 'MultiPolygon') {
    for (const poly of geometry.coordinates) {
      for (const ring of poly) {
        for (const [lon, lat] of ring) {
          out.push([lat, lon]);
        }
      }
    }
  }
}

function MapViewportController({
  volcanoLat,
  volcanoLon,
  features,
  airports,
  fitKey,
}: {
  volcanoLat: number;
  volcanoLon: number;
  features: PlumeGeoJSONFeature[];
  airports: GISAirportRecord[];
  fitKey: string;
}) {
  const map = useMap();

  useEffect(() => {
    map.invalidateSize();
    const points: [number, number][] = [[volcanoLat, volcanoLon]];
    for (const f of features) {
      collectGeometryLatLngs(f.geometry, points);
    }
    for (const ap of airports) {
      if (typeof ap.latitude === 'number' && typeof ap.longitude === 'number') {
        points.push([ap.latitude, ap.longitude]);
      }
    }
    if (points.length === 1) {
      map.setView(points[0], 9, { animate: true });
      return;
    }
    const bounds = L.latLngBounds(points);
    if (bounds.isValid()) {
      map.fitBounds(bounds, { padding: [32, 32], maxZoom: 11, animate: true });
    }
  }, [map, volcanoLat, volcanoLon, features, airports, fitKey]);

  return null;
}

export default function PlumeImpactMap({ result, resultId, selectedHorizon, layers }: Props) {
  const { volcano } = result.plume;
  const basemap = getCartoBasemapConfig();

  const filteredFeatures = useMemo(() => {
    return result.geometry.feature_collection.features
      .filter((f: PlumeGeoJSONFeature) => {
        const h = f.properties.forecast_horizon_hours;
        if (selectedHorizon !== 'all' && h !== selectedHorizon) return false;
        const sem = f.properties.geometry_semantics;
        if (sem === 'projected_plume_position' && !layers.positions) return false;
        if (sem === 'plume_trajectory' && !layers.trajectory) return false;
        if (sem === 'operational_trajectory_corridor' && !layers.corridor) return false;
        return true;
      })
      .slice()
      .sort((a, b) => LAYER_ORDER[a.properties.geometry_semantics] - LAYER_ORDER[b.properties.geometry_semantics]);
  }, [result.geometry.feature_collection.features, selectedHorizon, layers]);

  const filteredCollection: GeoJSONTypes.FeatureCollection = useMemo(() => {
    return {
      type: 'FeatureCollection',
      features: filteredFeatures as unknown as GeoJSONTypes.Feature[],
    };
  }, [filteredFeatures]);

  const activeGisAirports: GISAirportRecord[] = useMemo(() => {
    if (!layers.airports || result.gis_analysis.status !== 'completed') return [];
    const targetHorizon = selectedHorizon === 'all' ? 3 : selectedHorizon;
    const match =
      result.gis_analysis.results.find((r) => r.forecast_horizon_hours === targetHorizon) ??
      result.gis_analysis.results[result.gis_analysis.results.length - 1];
    return match ? match.gis_result.airports : [];
  }, [layers.airports, result.gis_analysis, selectedHorizon]);

  const geoJsonKey = `sim-${resultId}-${selectedHorizon}-${layers.positions}-${layers.trajectory}-${layers.corridor}`;

  return (
    <div className="space-y-2">
      <div className="h-[380px] w-full overflow-hidden rounded-xl border border-slate-200">
        <MapContainer
          center={[volcano.latitude, volcano.longitude]}
          zoom={8}
          style={{ height: '100%', width: '100%', background: '#E8EDF3' }}
          scrollWheelZoom
        >
          <TileLayer attribution={basemap.attribution} url={basemap.url} />
          <MapViewportController
            volcanoLat={volcano.latitude}
            volcanoLon={volcano.longitude}
            features={filteredFeatures}
            airports={activeGisAirports}
            fitKey={geoJsonKey}
          />
          <Marker position={[volcano.latitude, volcano.longitude]} icon={volcanoIcon}>
            <Popup>
              <div className="text-xs">
                <p className="font-semibold">
                  {volcano.name} ({volcano.code})
                </p>
                <p>Elevasi: {volcano.elevation_m} m</p>
                <p>
                  Koordinat: {volcano.latitude.toFixed(4)}, {volcano.longitude.toFixed(4)}
                </p>
              </div>
            </Popup>
          </Marker>

          <GeoJSON
            key={geoJsonKey}
            data={filteredCollection}
            pointToLayer={(feature, latlng) => {
              const h = Number(feature.properties?.forecast_horizon_hours ?? 1);
              const color = HORIZON_COLORS[h] ?? '#DC2626';
              return L.circleMarker(latlng, {
                radius: 7,
                color: '#FFFFFF',
                weight: 2,
                fillColor: color,
                fillOpacity: 0.95,
              });
            }}
            style={(feature) => {
              const h = Number(feature?.properties?.forecast_horizon_hours ?? 1);
              const color = HORIZON_COLORS[h] ?? '#DC2626';
              const sem = feature?.properties?.geometry_semantics;
              if (sem === 'plume_trajectory') {
                return { color, weight: 3, opacity: 0.9 };
              }
              return {
                color,
                weight: 2,
                dashArray: '4 4',
                fillColor: color,
                fillOpacity: 0.18,
              };
            }}
            onEachFeature={(feature, layer) => {
              const p = feature.properties as PlumeGeoJSONFeature['properties'];
              if (p.geometry_semantics === 'projected_plume_position' && feature.geometry.type === 'Point') {
                const coords = feature.geometry.coordinates as [number, number];
                layer.bindPopup(
                  buildPopupElement(`${p.volcano_code} (+${p.forecast_horizon_hours}h)`, [
                    `Timestamp: ${p.forecast_timestamp}`,
                    `Lon: ${coords[0].toFixed(4)}`,
                    `Lat: ${coords[1].toFixed(4)}`,
                  ]),
                );
              } else if (p.geometry_semantics === 'operational_trajectory_corridor') {
                layer.bindPopup(
                  buildPopupElement(`Koridor Operasional (+${p.forecast_horizon_hours}h)`, [
                    'Shape: Tapered operational corridor',
                    `Maximum half-width: ${p.corridor_half_width_m} m`,
                    `Maximum total width: ${p.corridor_width_m} m`,
                    'Bukan observed ash footprint maupun dispersion footprint.',
                    `Timestamp: ${p.forecast_timestamp}`,
                  ]),
                );
              }
            }}
          />

          {activeGisAirports.map((ap) => {
            if (typeof ap.latitude !== 'number' || typeof ap.longitude !== 'number') return null;
            const label = ap.iata_code || ap.ident || 'APT';
            return (
              <Marker
                key={`${ap.ident ?? ap.name}-${label}`}
                position={[ap.latitude, ap.longitude]}
                icon={createAirportIcon(label, ap.in_ash_polygon)}
              >
                <Popup>
                  <div className="text-xs">
                    <p className="font-semibold">
                      {ap.name} ({label})
                    </p>
                    <p>
                      {ap.in_ash_polygon
                        ? 'Beririsan secara geometris dengan koridor proyeksi.'
                        : 'Tidak terdeteksi irisan geometris dengan koridor yang dianalisis.'}
                    </p>
                  </div>
                </Popup>
              </Marker>
            );
          })}

          <CircleMarker
            center={[volcano.latitude, volcano.longitude]}
            radius={3}
            pathOptions={{ color: '#0B1220', fillOpacity: 1 }}
          />
        </MapContainer>
      </div>

      {basemap.configNotice && (
        <div
          role="status"
          className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900"
        >
          {basemap.configNotice}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-4 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-700">
        <span className="font-semibold">Legenda:</span>
        <span className="flex items-center gap-1.5">
          <span className="inline-block h-2.5 w-2.5 rounded-full bg-red-600" /> +1h
        </span>
        <span className="flex items-center gap-1.5">
          <span className="inline-block h-2.5 w-2.5 rounded-full bg-amber-600" /> +2h
        </span>
        <span className="flex items-center gap-1.5">
          <span className="inline-block h-2.5 w-2.5 rounded-full bg-blue-600" /> +3h
        </span>
        <span>▲ Gunung berapi sumber</span>
        <span>✈ Bandara</span>
        <span className="text-slate-500">Garis: lintasan plume · Area putus-putus: koridor lintasan operasional</span>
        {selectedHorizon === 'all' && result.gis_analysis.status === 'completed' && (
          <span className="font-medium text-slate-800">
            Status marker bandara saat &apos;Semua Horizon&apos; dipilih menggunakan hasil +3h.
          </span>
        )}
      </div>
    </div>
  );
}
