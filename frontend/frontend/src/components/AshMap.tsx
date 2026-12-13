import { useEffect, useMemo } from 'react';
import { CircleMarker, GeoJSON, MapContainer, Marker, Polygon, Popup, TileLayer, useMap } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import type { Analysis, Airport, Horizon, LatLng, Volcano } from '../types';
import type { BoundaryFC } from '../lib/geo';
import { destination } from '../lib/geo';
import { getCartoBasemapConfig } from '../lib/basemap';
import { LEVEL_META } from '../lib/rules';

export interface Layers { plume: boolean; volcanoes: boolean; airports: boolean; boundaries: boolean; wind: boolean; areas: boolean }
export const DEFAULT_LAYERS: Layers = { plume: true, volcanoes: true, airports: true, boundaries: true, wind: true, areas: true };

const volcanoIcon = (active: boolean) =>
  L.divIcon({ className: '', iconSize: [26, 26], iconAnchor: [13, 20],
    html: `<svg width="26" height="26" viewBox="0 0 26 26"><path d="M13 3 L24 22 H2 Z" fill="${active ? '#DC2626' : '#475569'}" stroke="#fff" stroke-width="2"/></svg>` });
const airportIcon = (code: string, hit: boolean | null) =>
  L.divIcon({ className: '', iconSize: [44, 20], iconAnchor: [22, 10],
    html: `<div style="display:flex;align-items:center;gap:3px;background:#fff;border:1.5px solid ${hit ? '#DC2626' : '#2563EB'};border-radius:10px;padding:1px 5px;font:600 10px Inter,sans-serif;color:#0B1220;white-space:nowrap">✈ ${code}</div>` });
const arrowIcon = (deg: number) =>
  L.divIcon({ className: '', iconSize: [18, 18], iconAnchor: [9, 9],
    html: `<svg width="18" height="18" viewBox="0 0 18 18" style="transform:rotate(${deg}deg)"><path d="M9 1 L15 15 L9 11.5 L3 15 Z" fill="#0369A1" stroke="#fff" stroke-width="1"/></svg>` });

function Fit({ analysis, pin, volcano }: { analysis: Analysis | null; pin?: LatLng | null; volcano?: Volcano }) {
  const map = useMap();
  useEffect(() => {
    if (pin) map.flyTo(pin, 11, { duration: 0.6 });
    else if (analysis) map.fitBounds(L.latLngBounds(analysis.polygons[3]).pad(0.25), { animate: true });
    else if (volcano) map.flyTo([volcano.lat, volcano.lng], 9, { duration: 0.6 });
  }, [analysis, pin, volcano, map]);
  return null;
}

interface Props {
  analysis: Analysis | null; volcano?: Volcano; volcanoes: Volcano[]; airports: Airport[]; boundaries: BoundaryFC | null;
  horizon: Horizon; layers?: Layers; height?: string; pin?: { pos: LatLng; label: string } | null;
  onSelectVolcano?: (id: string) => void; onSelectAirport?: (ident: string) => void; selectedAirport?: string;
}

export default function AshMap({ analysis, volcano, volcanoes, airports, boundaries, horizon, layers = DEFAULT_LAYERS, height = '100%', pin, onSelectVolcano, onSelectAirport, selectedAirport }: Props) {
  const arrows = useMemo(() => {
    if (!analysis) return [];
    const { scenario, moveToDeg, polygons } = analysis;
    const len = Math.max(...polygons[3].map((p) => Math.hypot(p[0] - scenario.volcano.lat, p[1] - scenario.volcano.lng))) * 111;
    return [0.25, 0.5, 0.75].map((f) => destination(scenario.volcano.lat, scenario.volcano.lng, moveToDeg, len * f));
  }, [analysis]);
  const opacity: Record<Horizon, number> = { 1: 0.32, 2: 0.2, 3: 0.12 };

  const basemap = getCartoBasemapConfig();
  return (
    <MapContainer center={[-7.9, 112.9]} zoom={8} style={{ height, width: '100%', background: '#E8EDF3' }} className="rounded-xl" scrollWheelZoom>
      <TileLayer attribution={basemap.attribution} url={basemap.url} />
      <Fit analysis={analysis} pin={pin?.pos} volcano={volcano} />
      {layers.boundaries && boundaries && (
        <GeoJSON data={boundaries as any} style={{ color: '#94A3B8', weight: 1, fillOpacity: 0.03 }} interactive={false} />
      )}
      {layers.plume && analysis && ([3, 2, 1] as Horizon[]).filter((h) => h >= horizon).map((h) => (
        <Polygon key={h} positions={analysis.polygons[h]} interactive={false}
          pathOptions={{ color: h === horizon ? '#B91C1C' : '#EF4444', weight: h === horizon ? 2.5 : 1, dashArray: h === horizon ? undefined : '4 4', fillColor: '#EF4444', fillOpacity: h === horizon ? 0.32 : opacity[h] * 0.6 }} />
      ))}
      {layers.wind && arrows.map((p, i) => <Marker key={i} position={p} icon={arrowIcon(analysis!.moveToDeg)} interactive={false} />)}
      {layers.areas && analysis?.areas.filter((a) => a.level !== 'NONE' || a.firstHorizon).map((a) => (
        <CircleMarker key={a.id} center={[a.lat, a.lng]} radius={5}
          pathOptions={{ color: '#fff', weight: 1.5, fillColor: LEVEL_META[a.level].hex, fillOpacity: 0.95 }}>
          <Popup><b>{a.name}</b>, {a.kabupaten}<br />{LEVEL_META[a.level].symbol} {LEVEL_META[a.level].label}</Popup>
        </CircleMarker>
      ))}
      {layers.volcanoes && volcanoes.map((v) => (
        <Marker key={v.id} position={[v.lat, v.lng]} icon={volcanoIcon(analysis?.scenario.volcano.id === v.id)}
          eventHandlers={{ click: () => onSelectVolcano?.(v.id) }}>
          <Popup><b>{v.name}</b><br />{v.report ? `Latest report: ${v.report.columnKm} km column` : 'No report'}</Popup>
        </Marker>
      ))}
      {layers.airports && airports.map((a) => {
        const hit = analysis ? analysis.airports[horizon].find((x) => x.airport.ident === a.ident)?.intersects ?? null : null;
        return (
          <Marker key={a.ident} position={[a.latitude, a.longitude]} icon={airportIcon(a.iata_code ?? a.ident, hit)} zIndexOffset={selectedAirport === a.ident ? 1000 : 0}
            eventHandlers={{ click: () => onSelectAirport?.(a.ident) }}>
            <Popup><b>{a.name}</b><br />{hit === null ? 'Unknown' : hit ? 'Overlaps the estimate' : 'No overlap in model'}</Popup>
          </Marker>
        );
      })}
      {pin && <CircleMarker center={pin.pos} radius={9} pathOptions={{ color: '#fff', weight: 3, fillColor: '#2563EB', fillOpacity: 1 }}><Popup>{pin.label}</Popup></CircleMarker>}
    </MapContainer>
  );
}
