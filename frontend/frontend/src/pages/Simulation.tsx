import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, PageTitle } from '../components/ui';
import { useApp } from '../context/AppContext';
import { simulationService, type SimParams } from '../services';

const INITIAL = { volcanoId: 'semeru', columnKm: '3', windFromDeg: '270', windSpeedKmh: '20', hours: '2' };

export default function Simulation() {
  const a = useApp();
  const nav = useNavigate();
  const [f, setF] = useState(INITIAL);
  const [errors, setErrors] = useState<string[]>([]);
  const set = (k: keyof typeof INITIAL) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });

  const run = () => {
    const p = { volcanoId: f.volcanoId, columnKm: Number(f.columnKm), windFromDeg: Number(f.windFromDeg), windSpeedKmh: Number(f.windSpeedKmh), hours: Number(f.hours) as 1 | 2 | 3 };
    const errs = simulationService.validate(p);
    setErrors(errs);
    if (errs.length) return;
    a.runSimulation(p as SimParams);
    nav('/map');
  };
  const inp = 'min-h-10 w-full rounded-lg border border-slate-300 px-3 text-sm';
  return (
    <>
      <PageTitle title="Eruption Simulation Center" sub="Run a demonstration scenario when there is no active eruption or data is unavailable. Results are labelled SIMULATION." />
      <Card className="max-w-2xl">
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="text-sm">Volcano<select className={inp} value={f.volcanoId} onChange={set('volcanoId')}>{a.volcanoes.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}</select></label>
          <label className="text-sm">Prediction duration<select className={inp} value={f.hours} onChange={set('hours')}><option value="1">1 hour</option><option value="2">2 hours</option><option value="3">3 hours</option></select></label>
          <label className="text-sm">Ash column height (km)<input className={inp} type="number" step="0.1" value={f.columnKm} onChange={set('columnKm')} /></label>
          <label className="text-sm">Wind from (°, 0–360)<input className={inp} type="number" value={f.windFromDeg} onChange={set('windFromDeg')} /></label>
          <label className="text-sm">Wind speed (km/h)<input className={inp} type="number" value={f.windSpeedKmh} onChange={set('windSpeedKmh')} /></label>
        </div>
        {errors.length > 0 && <ul role="alert" className="mt-4 list-disc rounded-lg bg-red-50 p-3 pl-7 text-sm text-red-700">{errors.map((e) => <li key={e}>{e}</li>)}</ul>}
        <div className="mt-5 flex flex-wrap gap-2">
          <button onClick={run} className="rounded-lg bg-[#0B1220] px-4 py-2 text-sm font-medium text-white">Run Simulation</button>
          <button onClick={() => { setF(INITIAL); setErrors([]); }} className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium">Reset</button>
          {a.simulation && <button onClick={a.exitSimulation} className="rounded-lg border border-purple-300 px-4 py-2 text-sm font-medium text-purple-700">Exit simulation</button>}
        </div>
        <p className="mt-4 text-xs text-slate-500">Simulation results are never shown as real conditions. “Exit” returns the app to the previous (demo) data.</p>
      </Card>
    </>
  );
}
