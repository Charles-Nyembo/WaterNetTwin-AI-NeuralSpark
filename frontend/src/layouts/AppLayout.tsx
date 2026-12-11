import { NavLink, Outlet } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { api } from "../services/api";
import { Badge, dt } from "../components/ui";

const NAV = [
  ["/", "Tableau de bord", "M3 13h8V3H3v10zm0 8h8v-6H3v6zm10 0h8V11h-8v10zm0-18v6h8V3h-8z"],
  ["/network", "Jumeau du réseau", "M12 2a3 3 0 1 1 0 6 3 3 0 0 1 0-6zM5 16a3 3 0 1 1 0 6 3 3 0 0 1 0-6zm14 0a3 3 0 1 1 0 6 3 3 0 0 1 0-6zM11 8h2v4h5v4h-2v-2H8v2H6v-4h5z"],
  ["/simulation", "Centre de simulation", "M8 5v14l11-7z"],
  ["/anomalies", "Détection d'anomalies", "M1 21h22L12 2 1 21zm12-3h-2v-2h2v2zm0-4h-2v-4h2v4z"],
  ["/leaks", "Localisation des fuites", "M12 2C8 7 5 10.5 5 14a7 7 0 0 0 14 0c0-3.5-3-7-7-12z"],
  ["/maintenance", "Maintenance prédictive", "M22.7 19l-9.1-9.1c.9-2.3.4-5-1.5-6.9-2-2-5-2.4-7.4-1.3L9 6 6 9 1.6 4.7C.4 7.1.9 10.1 2.9 12.1c1.9 1.9 4.6 2.4 6.9 1.5l9.1 9.1c.4.4 1 .4 1.4 0l2.3-2.3c.5-.4.5-1.1.1-1.4z"],
  ["/interventions", "Interventions", "M9 16.2 4.8 12l-1.4 1.4L9 19 21 7l-1.4-1.4L9 16.2z"],
  ["/history", "Historique", "M13 3a9 9 0 0 0-9 9H1l3.9 3.9L9 12H6a7 7 0 1 1 2.1 5l-1.4 1.4A9 9 0 1 0 13 3zm-1 5v5l4.3 2.5.7-1.2-3.5-2.1V8H12z"],
] as const;

export default function AppLayout() {
  const { data } = useApi(() => api.dashboard());
  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <svg viewBox="0 0 32 32" width="30" height="30"><rect width="32" height="32" rx="7" fill="#123A6B" /><path d="M16 6c4 5 7 8.5 7 12a7 7 0 0 1-14 0c0-3.5 3-7 7-12z" fill="#14B8A6" /></svg>
          <div>
            <div className="brand-name">WATERNetTwin <span>AI</span></div>
            <div className="brand-sub">Jumeau numérique hydraulique</div>
          </div>
        </div>
        <nav>
          {NAV.map(([to, label, icon]) => (
            <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) => (isActive ? "active" : "")}>
              <svg viewBox="0 0 24 24" width="18" height="18"><path d={icon} fill="currentColor" /></svg>
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-foot">
          Réseau <b>simulé</b> (WNTR) — aucune donnée d'un exploitant réel.
          <br />Hackathon J2I 2026 · Projet 02
        </div>
      </aside>
      <main className="main">
        <header className="topbar">
          <div>
            <span className="muted">Horloge du jumeau (UTC simulée) : </span>
            <b>{data?.last_run ? dt(data.last_run.twin_end) : "aucune journée simulée"}</b>
          </div>
          <div className="topbar-right">
            {data && (
              <>
                <span className="muted">État du réseau</span>
                <Badge value={data.overall_status === "normal" ? "normal" : data.overall_status === "critique" ? "critical" : "medium"}
                  label={data.overall_status === "normal" ? "Normal" : data.overall_status === "critique" ? "Critique" : "Alerte"} />
              </>
            )}
          </div>
        </header>
        <div className="content">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
