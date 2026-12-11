import { useState } from "react";
import { Link } from "react-router-dom";
import { useApi, useRunTracker } from "../hooks/useApi";
import { api } from "../services/api";
import { Badge, Card, Empty, ErrorBox, Loading, TYPE_LABEL, dt, fmt, pct } from "../components/ui";
import { hourLabel } from "../components/SeriesChart";

const PURPOSE: Record<string, string> = { scenario: "scénario", verification: "vérification", baseline: "référence" };

export default function SimulationHistory() {
  const runs = useApi(() => api.runs(200));
  const events = useApi(() => api.twinHistory(undefined, 150));
  const [sel, setSel] = useState<number | null>(null);
  const { run: replay, track, error } = useRunTracker();
  const [err, setErr] = useState<string | null>(null);
  const r = runs.data?.find((x) => x.id === sel) ?? runs.data?.[0];

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Historique des simulations</h1>
          <p>Chaque journée simulée est enregistrée avec son scénario (paramètres, graine), la qualité des données, le
            résultat de la détection et les anomalies créées. Un scénario peut être rejoué à l'identique (même graine).
            Le journal du jumeau trace chaque mise à jour d'état.</p>
        </div>
      </div>
      <div className="grid g-main">
        <Card title="Journées simulées">
          {!runs.data ? <Loading /> : runs.data.length === 0 ? <Empty>Aucune simulation. <Link to="/simulation">Lancer un scénario</Link>.</Empty> : (
            <div className="scroll">
              <table>
                <thead><tr><th>#</th><th>Période (jumeau)</th><th>Scénario</th><th>Usage</th><th>Statut</th><th>Détection</th><th className="num">Qualité</th></tr></thead>
                <tbody>
                  {runs.data.map((x) => (
                    <tr key={x.id} className={`selectable ${r?.id === x.id ? "sel" : ""}`} onClick={() => setSel(x.id)}>
                      <td>{x.id}</td>
                      <td className="small-text">{hourLabel(x.twin_start)} → {hourLabel(x.twin_end)}</td>
                      <td>{x.scenario.name}<div className="muted small-text">{TYPE_LABEL[x.scenario.scenario_type]} · graine {x.scenario.seed}</div></td>
                      <td className="small-text">{PURPOSE[x.purpose] ?? x.purpose}</td>
                      <td><Badge value={x.status} /></td>
                      <td>{x.anomalies.length ? <Badge value={x.anomalies[0].severity} label={TYPE_LABEL[x.anomalies[0].anomaly_type]} /> : x.status === "completed" ? <span className="muted small-text">aucune alarme</span> : "—"}</td>
                      <td className="num">{pct(x.quality_report?.quality_ratio, 1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
        <div className="grid" style={{ alignContent: "start" }}>
          <Card title={r ? `Run #${r.id}` : "Détail"} actions={r && (
            <button className="small" disabled={replay?.status === "running" || replay?.status === "queued"}
              onClick={async () => { setErr(null); try { const n = await api.launchRun({ scenario_id: r.scenario_id }); track(n.id); } catch (e) { setErr((e as Error).message); } }}>
              Rejouer ce scénario</button>)}>
            {!r ? <Empty>—</Empty> : (
              <>
                <dl className="kv">
                  <dt>Scénario</dt><dd>{r.summary?.scenario ?? r.scenario.name}</dd>
                  <dt>Paramètres</dt><dd className="mono">{JSON.stringify(Object.fromEntries(Object.entries(r.scenario.params).filter(([k, v]) => v !== null && !["extra", "demand_node_sd", "demand_time_sd", "roughness_sd", "name", "duration_h"].includes(k))))}</dd>
                  <dt>Incertitudes terrain</dt><dd className="small-text">demande nœud σ={r.scenario.params.demand_node_sd}, horaire σ={r.scenario.params.demand_time_sd}, rugosité σ={r.scenario.params.roughness_sd}</dd>
                  <dt>Score max / seuil</dt><dd>{fmt(r.detection?.max_score)} / {fmt(r.detection?.threshold)}</dd>
                  <dt>Qualité</dt><dd className="small-text">{Object.entries(r.quality_report?.counts ?? {}).map(([k, v]) => `${k} ${v}`).join(" · ")}</dd>
                  {r.summary?.hydraulics_field && <><dt>Pression min terrain</dt><dd>{fmt(r.summary.hydraulics_field.pressure_min_m)} m</dd></>}
                  {r.error && <><dt>Erreur</dt><dd style={{ color: "#B91C1C" }}>{r.error}</dd></>}
                </dl>
                {replay && <div className="info-box">Rejeu : run #{replay.id} — {replay.status}{replay.status === "completed" && ` · ${replay.anomalies.length ? TYPE_LABEL[replay.anomalies[0].anomaly_type] : "aucune alarme"}`}</div>}
                <ErrorBox error={err ?? error} />
              </>
            )}
          </Card>
          <Card title="Journal du jumeau numérique (150 derniers événements)">
            {!events.data ? <Loading /> : (
              <ul className="timeline scroll" style={{ maxHeight: 420 }}>
                {events.data.filter((e) => e.event_type !== "observations_assimilated" || !e.asset_id).map((e) => (
                  <li key={e.id} className={e.source === "operator" ? "op" : e.source === "ai" ? "ai" : ""}>
                    <b>{e.event_type}</b>{e.asset_id && <> · <Link to={`/network?asset=${e.asset_id}`}>{e.asset_id}</Link></>}
                    <span className="muted small-text"> · {e.source} · {dt(e.twin_time)}{e.run_id ? ` · run #${e.run_id}` : ""}</span>
                    {e.state_after?.operational_status && <div className="small-text">statut : {e.state_before?.operational_status ?? "?"} → <b>{e.state_after.operational_status}</b></div>}
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </div>
    </>
  );
}
