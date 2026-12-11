import { BrowserRouter, Route, Routes } from "react-router-dom";
import AppLayout from "./layouts/AppLayout";
import Dashboard from "./pages/Dashboard";
import NetworkTwin from "./pages/NetworkTwin";
import SimulationCenter from "./pages/SimulationCenter";
import AnomalyDetection from "./pages/AnomalyDetection";
import LeakLocalization from "./pages/LeakLocalization";
import PredictiveMaintenance from "./pages/PredictiveMaintenance";
import Interventions from "./pages/Interventions";
import SimulationHistory from "./pages/SimulationHistory";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppLayout />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/network" element={<NetworkTwin />} />
          <Route path="/simulation" element={<SimulationCenter />} />
          <Route path="/anomalies" element={<AnomalyDetection />} />
          <Route path="/leaks" element={<LeakLocalization />} />
          <Route path="/maintenance" element={<PredictiveMaintenance />} />
          <Route path="/interventions" element={<Interventions />} />
          <Route path="/history" element={<SimulationHistory />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
