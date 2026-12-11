import { Link, useNavigate } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { api } from "../services/api";
import { Badge, Card, Empty, ErrorBox, Kpi, Loading, TYPE_LABEL, dt, fmt, pct } from "../components/ui";
import NetworkGraph, { GraphLegend } from "../components/NetworkGraph";
import SeriesChart, { hourLabel } from "../components/SeriesChart";

export default function Dashboard() {
  const nav = useNavigate();
  const sum = useApi(() => api.dashboard());
  const net = useApi(() => api.network());
  const last = useApi(async () => {
    const runs = await api.runs(1);
    return runs.length && runs[0].status === "completed" ? api.run(runs[0].id) : null;
  });
  if (sum.loading && !sum.data) return <Loading what="du tableau de bord" />;
  if (sum.error) return <ErrorBox error={sum.error} />;
  const d = sum.data!;
  const k = d.kpi ?? {};
  const s = last.data?.series;
  const scoreData = s ? s.timestamps.map((t, i) => ({ t: hourLabel(t), score: s.score_window[i] })) : [];
  const tankData = s ? s.timestamps.map((t, i) => ({ t: hourLabel(t), T1: s.observed["S-L-T1"][i], T2: s.observed["S-L-T2"][i] })) : [];
  const alarm = last.data?.detection?.alarm_idx;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Tableau de bord</h1>
          <p>État général du réseau municipal simulé, calculé à partir des observations validées de la dernière journée
            assimilée par le jumeau numérique.</p>
        </div>
        {!d.last_run && <button className="primary" onClick={() => nav("/simulation")}>Lancer une première journée</button>}
      </div>
      <div className="kpis">
        <Kpi label="Nœuds" value={d.network.nodes} hint="jonctions + bâche + réservoirs" />
        <Kpi label="Conduites" value={d.network.pipes} hint={`${d.network.links} arcs dont pompes et vannes`} />
        <Kpi label="Capteurs" value={d.network.sensors} tone="info" />
        <Kpi label="Pression moyenne observée" value={fmt(k.pressure_mean_observed_m)} unit="m" />
        <Kpi label="Débit produit (observé)" value={fmt(k.supply_flow_observed_lps)} unit="L/s"
          hint={`jumeau : ${fmt(k.supply_flow_twin_lps)} L/s`} />
        <Kpi label="Niveau T1 / T2" value={`${fmt(k.tank_levels_m?.T1, 2)} / ${fmt(k.tank_levels_m?.T2, 2)}`} unit="m" />
        <Kpi label="Anomalies ouvertes" value={d.open_anomalies.length} tone={d.open_anomalies.length ? "crit" : "ok"} />
        <Kpi label="Conduites suspectes" value={d.suspected_pipes} tone={d.suspected_pipes ? "warn" : "ok"} />
        <Kpi label="Risque élevé (vulnérabilité)" value={d.high_risk_pipes} tone={d.high_risk_pipes ? "warn" : "ok"}
          hint="score expérimental, historique de casses synthétique" />
        <Kpi label="Qualité des données" value={pct(k.data_quality_ratio, 1)} tone="info" />
      </div>
      <div className="grid g-main">
        <Card title="Réseau — état opérationnel des actifs" actions={<Link to="/network">Ouvrir le jumeau →</Link>}>
          {net.data ? <><NetworkGraph network={net.data} height={430} onSelect={(id) => nav(`/network?asset=${id}`)} /><GraphLegend mode="status" /></> : <Loading />}
        </Card>
        <div className="grid">
          <Card title="Anomalies ouvertes" actions={<Link to="/anomalies">Détail →</Link>}>
            {d.open_anomalies.length === 0 ? <Empty>Aucune anomalie ouverte.</Empty> : (
              <table><tbody>
                {d.open_anomalies.slice(0, 5).map((a: any) => (
                  <tr key={a.id} className="selectable" onClick={() => nav(`/anomalies?id=${a.id}`)}>
                    <td>#{a.id}</td><td>{TYPE_LABEL[a.anomaly_type]}</td><td><Badge value={a.severity} /></td>
                    <td className="muted small-text">{dt(a.detected_at)}</td>
                  </tr>
                ))}
              </tbody></table>
            )}
          </Card>
          <Card title="Interventions prioritaires" actions={<Link to="/interventions">Gérer →</Link>}>
            {d.priority_interventions.length === 0 ? <Empty>Aucune intervention en attente.</Empty> : (
              <table><tbody>
                {d.priority_interventions.map((i: any) => (
                  <tr key={i.id} className="selectable" onClick={() => nav(`/interventions?id=${i.id}`)}>
                    <td>#{i.id}</td><td>{i.title}</td><td><Badge value={i.status} /></td>
                  </tr>
                ))}
              </tbody></table>
            )}
          </Card>
          <Card title="Scénario de démonstration">
            <ol className="small-text" style={{ margin: 0, paddingLeft: 18, lineHeight: 1.7 }}>
              <li><Link to="/simulation">Simuler une journée normale</Link>, puis une fuite sur une conduite.</li>
              <li><Link to="/anomalies">Détection</Link> : alerte, type, mesures justificatives.</li>
              <li><Link to="/leaks">Localisation</Link> : classement des conduites et incertitude.</li>
              <li><Link to="/maintenance">Risque & interventions simulées</Link>.</li>
              <li><Link to="/interventions">Décision de l'opérateur</Link>, exécution puis vérification.</li>
            </ol>
          </Card>
        </div>
      </div>
      <div className="grid g2" style={{ marginTop: 16 }}>
        <Card title={`Score d'anomalie a_W(t) — dernière journée${d.last_run ? ` (#${d.last_run.id})` : ""}`}>
          {s ? <SeriesChart data={scoreData} series={[{ key: "score", label: "a_W = W·ēᵀΣ⁻¹ē", color: "#1B6CA8" }]}
            threshold={s.threshold} markerX={alarm !== null && alarm !== undefined ? scoreData[alarm]?.t : undefined} /> : <Empty>Aucune journée simulée.</Empty>}
        </Card>
        <Card title="Niveaux des réservoirs (observés)">
          {s ? <SeriesChart data={tankData} unit="m" series={[{ key: "T1", label: "Château d'eau T1", color: "#1B6CA8" }, { key: "T2", label: "Réservoir T2", color: "#14B8A6" }]} /> : <Empty>—</Empty>}
        </Card>
      </div>
    </>
  );
}
