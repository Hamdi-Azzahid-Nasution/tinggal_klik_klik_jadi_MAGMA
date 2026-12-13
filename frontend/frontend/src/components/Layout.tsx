import { useState } from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import { BarChart3, FlaskConical, Info, LayoutDashboard, Map as MapIcon, Menu, MapPin, Mountain, Plane, RefreshCw, X } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { useScenario } from '../context/ScenarioContext';
import { DataSourceBadge } from './ui';
import { resolveSimulationDataSourceStatus } from '../lib/dataSource';
import { DATA_SOURCE } from '../services';
import { fmtWIB } from '../lib/format';

const NAV = [
  { to: '/', label: 'Overview Dashboard', icon: LayoutDashboard },
  { to: '/volcanoes', label: 'Volcano Monitoring', icon: Mountain },
  { to: '/map', label: 'Ash Dispersion Map', icon: MapIcon },
  { to: '/impact', label: 'Impact & Air Quality', icon: BarChart3 },
  { to: '/aviation', label: 'Aviation Risk', icon: Plane },
  { to: '/location', label: 'Location Checker', icon: MapPin },
  { to: '/simulation', label: 'Simulation Center', icon: FlaskConical },
  { to: '/sources', label: 'Data Sources & Disclaimer', icon: Info },
];

export default function Layout() {
  const [open, setOpen] = useState(false);
  const { simulation, exitSimulation, lastUpdated, refresh, status } = useApp();
  const { activeVolcano, matchingSimulationResult, dataMode } = useScenario();
  return (
    <div className="flex min-h-screen bg-[#F4F7FB] text-slate-800">
      {open && <div className="fixed inset-0 z-[1200] bg-black/40 lg:hidden" onClick={() => setOpen(false)} />}
      <aside className={`fixed inset-y-0 left-0 z-[1300] w-64 transform bg-[#0B1220] p-4 text-slate-200 transition lg:static lg:translate-x-0 ${open ? 'translate-x-0' : '-translate-x-full'}`}>
        <div className="mb-6 flex items-center justify-between">
          <div><div className="text-sm font-bold text-white">Volcanic Ash Prediction</div><div className="text-xs text-slate-400">East Java</div></div>
          <button className="lg:hidden" onClick={() => setOpen(false)} aria-label="Close menu"><X size={20} /></button>
        </div>
        <nav className="space-y-1">
          {NAV.map(({ to, label, icon: I }) => (
            <NavLink key={to} to={to} end={to === '/'} onClick={() => setOpen(false)}
              className={({ isActive }) => `flex items-center gap-2 rounded-lg px-3 py-2 text-sm ${isActive ? 'bg-[#14243B] text-sky-300' : 'hover:bg-[#14243B]/60'}`}>
              <I size={16} />{label}
            </NavLink>
          ))}
        </nav>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-[1100] border-b border-slate-200 bg-white px-3 py-2 sm:px-5">
          <div className="flex flex-wrap items-center gap-2">
            <button className="rounded-lg p-2 hover:bg-slate-100 lg:hidden" onClick={() => setOpen(true)} aria-label="Open menu"><Menu size={20} /></button>
            <div className="min-w-0 flex-1">
              <div className="truncate text-sm font-semibold">Volcanic Ash Prediction System · East Java</div>
              <div className="flex flex-wrap items-center gap-x-2 text-xs text-slate-500">
                <span>Data Sources: {DATA_SOURCE.label} · Last Updated {fmtWIB(lastUpdated?.toISOString())}</span>
                <span className="font-medium text-slate-700" data-testid="active-scenario-indicator">
                  · Active Scenario: {activeVolcano ? `${activeVolcano.name} (${activeVolcano.code})` : 'Belum dipilih'}
                </span>
              </div>
            </div>
            {(() => {
              const headerSourceMeta = resolveSimulationDataSourceStatus({
                result: matchingSimulationResult,
                dataMode,
              });
              return <DataSourceBadge meta={headerSourceMeta} />;
            })()}
            <button onClick={refresh} className="inline-flex min-h-9 items-center gap-1 rounded-lg border border-slate-200 px-3 text-sm hover:bg-slate-50">
              <RefreshCw size={14} /> Refresh Data
            </button>
          </div>
          {simulation && (
            <div className="mt-2 flex items-center justify-between rounded-lg bg-purple-50 px-3 py-1.5 text-xs text-purple-800">
              <span><b>SIMULATION</b> · results are a scenario, not real conditions.</span>
              <button className="font-semibold underline" onClick={exitSimulation}>Exit</button>
            </div>
          )}
        </header>

        <main className="min-w-0 flex-1 overflow-x-hidden p-3 sm:p-5">
          {status === 'error' ? <div className="rounded-lg bg-red-50 p-4 text-sm text-red-700">Data is unavailable. Please try Refresh Data or use the Simulation Center.</div> : <Outlet />}
        </main>

        <footer className="border-t border-slate-200 bg-white px-3 py-3 text-[11px] leading-relaxed text-slate-500 sm:px-5">
          <p><b>Disclaimer.</b> Volcanic ash dispersion shown is an estimate based on atmospheric wind-vector modelling and public data. It is not an official warning and does not replace information or instructions from PVMBG, BMKG, BPBD, or other authorities. <NavLink className="underline" to="/sources">Details</NavLink></p>
          <p><b>Disclaimer (ID).</b> Informasi sebaran abu vulkanik merupakan estimasi berbasis pemodelan vektor angin atmosfer dan data publik. Informasi ini bukan peringatan resmi dan tidak menggantikan informasi maupun instruksi dari PVMBG, BMKG, BPBD, atau otoritas terkait.</p>
        </footer>
      </div>
    </div>
  );
}
