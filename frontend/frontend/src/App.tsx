import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { AppProvider } from './context/AppContext';
import { ScenarioProvider } from './context/ScenarioContext';
import Layout from './components/Layout';
import Overview from './pages/Overview';
import Volcanoes from './pages/Volcanoes';
import MapPage from './pages/MapPage';
import Impact from './pages/Impact';
import Aviation from './pages/Aviation';
import Location from './pages/Location';
import Simulation from './pages/Simulation';
import Sources from './pages/Sources';

export default function App() {
  return (
    <ScenarioProvider>
      <AppProvider>
        <BrowserRouter>
          <Routes>
            <Route element={<Layout />}>
              <Route index element={<Overview />} />
              <Route path="volcanoes" element={<Volcanoes />} />
              <Route path="map" element={<MapPage />} />
              <Route path="impact" element={<Impact />} />
              <Route path="aviation" element={<Aviation />} />
              <Route path="location" element={<Location />} />
              <Route path="simulation" element={<Simulation />} />
              <Route path="sources" element={<Sources />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </AppProvider>
    </ScenarioProvider>
  );
}
