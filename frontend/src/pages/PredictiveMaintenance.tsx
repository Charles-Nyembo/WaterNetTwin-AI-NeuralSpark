import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { notifyTwinUpdated, useApi } from "../hooks/useApi";
import { api } from "../services/api";
import NetworkGraph, { GraphLegend } from "../components/NetworkGraph";
import { Badge, Card, ErrorBox, Loading, fmt, pct } from "../components/ui";
import type { PriorityRow } from "../types";

export default function PredictiveMaintenance() {
  const nav = useNavigate();
  const [params] = useSearchParams();
  const [w, setW] = useState({ w_risk: 1, w_criticality: 1, w_cost: 1, crews: 3 });
  const pr = useApi(() => api.priorities(w), [w.w_risk, w.w_criticality, w.w_cost, w.crews]);
  const risks = useApi(() => api.risks());
  const net = useApi(() => api.network());
  const metrics = useApi(() => api.metrics());
  const [sel, setSel] = useState<string | null>(params.get("pipe"));
  const [lps, setLps] = useState<number>(Number(params.get("lps")) || 3);
  const [comp, setComp] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const row: PriorityRow | undefined = pr.data?.priorities.find((p) => p.pipe_id === sel);
  const M = metrics.data?.maintenance;

  const simulate = async () => {
    if (!sel) return;
    setBusy(true); setErr(null); setComp(null);
    try { setComp(await api.simulateInterventions(sel, lps)); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };
  const propose = async (option: string, label: string) => {
    if (!sel) return;
    try {
      const iv = await api.createIntervention({ asset_id: sel, intervention_type: option, title: `${label} — ${sel}`,
        rationale: row ? `Priorité #${row.rank} : ${row.rationale}` : "Proposition opérateur après simulation", priority: row?.priority });
      setMsg(`Intervention #${iv.id} proposée.`);
      notifyTwinUpdated();
    } catch (e) { setErr((e as Error).message); }
  };

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Maintenance prédictive</h1>
          <p>Score <b>expérimental</b> de vulnérabilité des conduites : probabilité de casse à 1 an apprise sur un historique de
            casses <b>synthétique</b> (loi documentée), à partir de l'âge, du matériau, du diamètre, des pressions simulées
            (moyenne, variabilité), du sol, du trafic et de l'historique. Il ne prédit pas une durée de vie réelle.
            Priorisation : Priority = Risk^wr × Criticality^wc / Cost^wk (variables normalisées).</p>
        </div>
      </div>
      <div className="grid g-main">
        <div className="grid" style={{ alignContent: "start" }}>
          <Card title="Classement des interventions de maintenance" actions={
            <div className="row small-text">
              {(["w_risk", "w_criticality", "w_cost"] as const).map((k) => (
                <label key={k} className="row">{k === "w_risk" ? "risque" : k === "w_criticality" ? "criticité" : "coût"}
                  <input type="number" min={0} max={5} step={0.5} value={w[k]} style={{ width: 58 }} onChange={(e) => setW({ ...w, [k]: Number(e.target.value) })} /></label>
              ))}
              <label className="row">équipes <input type="number" min={0} max={20} value={w.crews} style={{ width: 52 }} onChange={(e) => setW({ ...w, crews: Number(e.target.value) })} /></label>
            </div>}>
            {!pr.data ? <Loading /> : (
              <div className="scroll" style={{ maxHeight: 460 }}>
                <table>
                  <thead><tr><th>#</th><th>Conduite</th><th className="num">Vulnérab.</th><th className="num">P(fuite)</th><th className="num">Criticité</th><th className="num">Coût (USD)</th><th>Priorité</th><th>Ressources</th></tr></thead>
                  <tbody>
                    {pr.data.priorities.map((p) => (
                      <tr key={p.pipe_id} className={`selectable ${sel === p.pipe_id ? "sel" : ""}`} onClick={() => { setSel(p.pipe_id); setComp(null); }}>
                        <td>{p.rank}</td>
                        <td><b>{p.pipe_id}</b> <span className="muted small-text">{p.zone} · {p.material} · {p.install_year}</span></td>
                        <td className="num">{pct(p.risk_score)}</td>
                        <td className="num">{p.leak_probability > 0 ? pct(p.leak_probability) : "—"}</td>
                        <td className="num">{fmt(p.criticality, 2)}</td>
                        <td className="num">{fmt(p.cost_usd, 0)}{p.cost_unknown ? "*" : ""}</td>
                        <td><div className={`bar ${p.priority > 0.6 ? "crit" : p.priority > 0.3 ? "warn" : ""}`}><span style={{ width: `${p.priority * 100}%` }} /></div></td>
                        <td className="small-text">{p.resource_status === "planifiable" ? <Badge value="accepted" label="planifiable" /> : <span className="muted">en attente</span>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <p className="muted small-text">Coût = renouvellement indicatif (hypothèse : L × (60 + 0,9 × Ø) USD). Criticité = poids de service de la zone × impact hydraulique simulé de la fermeture de la conduite.</p>
          </Card>
          <Card title={sel ? `Simuler et comparer des interventions sur ${sel}` : "Simuler des interventions"}>
            {!sel ? <div className="muted">Sélectionnez une conduite dans le classement (ou depuis la page Localisation).</div> : (
              <>
                <div className="row">
                  <label className="row small-text">Fuite supposée (L/s)
                    <input type="number" min={0.5} max={30} step={0.5} value={lps} style={{ width: 80 }} onChange={(e) => setLps(Number(e.target.value))} /></label>
                  <button className="primary" disabled={busy} onClick={simulate}>{busy ? "Simulation WNTR…" : "Simuler 5 options"}</button>
                  {msg && <span className="small-text muted">{msg} <a href="#" onClick={(e) => { e.preventDefault(); nav("/interventions"); }}>Ouvrir</a></span>}
                </div>
                <ErrorBox error={err} />
                {comp && (
                  <>
                    <table style={{ marginTop: 10 }}>
                      <thead><tr><th>Option</th><th className="num">Volume perdu ({comp.options[0].horizon_days} j, m³)</th><th className="num">Non desservi (m³)</th><th className="num">P min (m)</th><th className="num">Nœuds &lt; 20 m</th><th className="num">Coût direct</th><th className="num">Coût équivalent</th><th></th></tr></thead>
                      <tbody>
                        {comp.options.map((o: any) => (
                          <tr key={o.option} style={o.recommended ? { background: "#ECFDF5" } : undefined}>
                            <td><b>{o.label}</b>{o.recommended && <> <Badge value="verified" label="recommandée" /></>}</td>
                            <td className="num">{fmt(o.leak_volume_m3_horizon, 0)}</td>
                            <td className="num">{fmt(o.unmet_demand_m3_horizon, 0)}</td>
                            <td className="num">{fmt(o.min_pressure_m, 1)}</td>
                            <td className="num">{o.nodes_below_20m}</td>
                            <td className="num">{fmt(o.direct_cost_usd, 0)}</td>
                            <td className="num"><b>{fmt(o.equivalent_cost_usd, 0)}</b></td>
                            <td>{o.option !== "none" && <button className="small" onClick={() => propose(o.option, o.label)}>Proposer</button>}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    <p className="muted small-text">Simulation WNTR 24 h (demande dépendante de la pression, 20 m requis) extrapolée sur {comp.options[0].horizon_days} jours.
                      Coût équivalent = coût direct + {comp.assumptions.water_value_usd_m3} USD/m³ perdu + {comp.assumptions.unmet_penalty_usd_m3} USD/m³ non desservi (hypothèses).
                      L'opérateur reste décisionnaire.</p>
                  </>
                )}
              </>
            )}
          </Card>
        </div>
        <div className="grid" style={{ alignContent: "start" }}>
          <Card title="Carte de vulnérabilité">
            {net.data ? <><NetworkGraph network={net.data} mode="risk" selected={sel} onSelect={(id) => { setSel(id); setComp(null); }} height={330} /><GraphLegend mode="risk" /></> : <Loading />}
          </Card>
          {row && (
            <Card title={`Pourquoi ${row.pipe_id} est-elle classée #${row.rank} ?`}>
              <div className="info-box">{row.rationale}</div>
              <h3 style={{ margin: "8px 0 6px" }}>Facteurs de priorité (écart à la conduite médiane, échelle log)</h3>
              {(["risk", "criticality", "cost"] as const).map((k) => (
                <div key={k} className="row" style={{ marginBottom: 4 }}>
                  <span style={{ width: 120 }}>{k === "risk" ? "Risque" : k === "criticality" ? "Criticité" : "Coût (inverse)"}</span>
                  <span className="num" style={{ width: 60 }}>{fmt(row.factors[k], 2)}</span>
                </div>
              ))}
              <h3 style={{ margin: "10px 0 6px" }}>Variables qui expliquent la vulnérabilité ({risks.data?.model})</h3>
              <table><tbody>{row.explanation.map((e) => (
                <tr key={e.feature}><td>{e.label}</td><td className="num">{fmt(e.value, e.value % 1 ? 2 : 0)}</td>
                  <td className="num" style={{ color: e.contribution > 0 ? "#B45309" : "#0F766E" }}>{e.contribution > 0 ? "▲" : "▼"} {fmt(Math.abs(e.contribution), 3)}</td></tr>
              ))}</tbody></table>
            </Card>
          )}
          <Card title="Évaluation des modèles de risque (test temporel 2023-2025)">
            {!M ? <Loading /> : (
              <>
                <table>
                  <thead><tr><th>Modèle</th><th className="num">Préc.</th><th className="num">Rappel</th><th className="num">F1</th><th className="num">ROC-AUC</th></tr></thead>
                  <tbody>{Object.entries(M.models).map(([k, v]: [string, any]) => (
                    <tr key={k} style={k === M.selected_model ? { fontWeight: 700 } : undefined}><td>{k}</td><td className="num">{fmt(v.test.precision, 2)}</td><td className="num">{fmt(v.test.recall, 2)}</td><td className="num">{fmt(v.test.f1, 2)}</td><td className="num">{fmt(v.test.roc_auc, 3)}</td></tr>
                  ))}
                    <tr><td className="muted">Âge seul (référence)</td><td /><td /><td /><td className="num muted">{fmt(M.baseline_age_only_test_auc, 3)}</td></tr>
                  </tbody>
                </table>
                <div className="warn-box">Données de défaillance synthétiques : ces scores mesurent la capacité à retrouver la loi génératrice, pas une performance sur un réseau réel.</div>
              </>
            )}
          </Card>
        </div>
      </div>
    </>
  );
}
