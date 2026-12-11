import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { notifyTwinUpdated, useApi, useRunTracker } from "../hooks/useApi";
import { api } from "../services/api";
import { Badge, Card, Empty, ErrorBox, Loading, TYPE_LABEL, fmt } from "../components/ui";
import type { Intervention } from "../types";

const FLOW = ["proposed", "accepted", "executed", "verified"] as const;

export default function Interventions() {
  const [params, setParams] = useSearchParams();
  const list = useApi(() => api.interventions());
  const [filter, setFilter] = useState<string>("active");
  const id = Number(params.get("id")) || list.data?.[0]?.id;
  const iv = list.data?.find((x) => x.id === id) as Intervention | undefined;
  const [operator, setOperator] = useState(() => localStorage.getItem("wnt-operator") ?? "Opérateur");
  const [comment, setComment] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const { run, track, error: runErr } = useRunTracker();

  useEffect(() => { localStorage.setItem("wnt-operator", operator); }, [operator]);
  useEffect(() => { if (run?.status === "completed" || run?.status === "failed") list.reload(); }, [run?.status]); // eslint-disable-line

  const act = async (fn: () => Promise<unknown>) => {
    if (iv) setParams({ id: String(iv.id) });
    setBusy(true); setErr(null);
    try { await fn(); setComment(""); await list.reload(); notifyTwinUpdated(); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };
  const shown = (list.data ?? []).filter((x) => filter === "all" ||
    (filter === "active" ? ["proposed", "accepted", "executed", "not_confirmed"].includes(x.status) : ["verified", "rejected"].includes(x.status)));
  const stepIdx = iv ? (iv.status === "not_confirmed" ? 2 : iv.status === "rejected" ? 0 : FLOW.indexOf(iv.status as any)) : -1;
  const sim = iv?.simulation;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Gestion des interventions</h1>
          <p>Le système propose ; l'opérateur décide. Une intervention <b>validée</b> est planifiée, une intervention
            <b> exécutée</b> est déclarée réalisée sur le terrain, et seule une journée d'observations postérieure permet au
            jumeau de la considérer comme <b>vérifiée</b> (anomalie disparue) ou <b>non confirmée</b>. Chaque décision est
            enregistrée et met à jour l'état du jumeau.</p>
        </div>
        <label className="field">Opérateur<input value={operator} maxLength={80} onChange={(e) => setOperator(e.target.value)} /></label>
      </div>
      <div className="grid g-main">
        <div className="grid" style={{ alignContent: "start" }}>
          {!iv ? <Card><Empty>Aucune intervention. Elles sont proposées automatiquement après une anomalie, ou depuis la page Maintenance.</Empty></Card> : (
            <Card title={`#${iv.id} · ${iv.title}`} actions={<Badge value={iv.status} />}>
              <div className="steps">
                {FLOW.map((f, i) => <span key={f} className={`step ${i < stepIdx || (i === stepIdx && iv.status === "verified") ? "done" : i === stepIdx ? "cur" : ""}`}>{["Proposée", "Validée", "Exécutée", "Vérifiée"][i]}</span>)}
                {iv.status === "rejected" && <span className="step">Rejetée</span>}
                {iv.status === "not_confirmed" && <span className="step" style={{ background: "#FEE2E2", color: "#991B1B" }}>Non confirmée</span>}
              </div>
              <dl className="kv">
                <dt>Type</dt><dd>{TYPE_LABEL[iv.intervention_type]}</dd>
                <dt>Actif</dt><dd><Link to={`/network?asset=${iv.asset_id}`}>{iv.asset_id}</Link></dd>
                <dt>Origine</dt><dd>{iv.source === "system" ? "recommandation du système" : iv.source === "field_inspection" ? "résultat d'inspection" : "opérateur"}{iv.anomaly_id && <> · <Link to={`/anomalies?id=${iv.anomaly_id}`}>anomalie #{iv.anomaly_id}</Link></>}</dd>
                <dt>Justification</dt><dd>{iv.rationale}</dd>
                <dt>Dates</dt><dd className="small-text">proposée {new Date(iv.created_at).toLocaleString("fr-FR")}{iv.validated_at && ` · décidée ${new Date(iv.validated_at).toLocaleString("fr-FR")}`}{iv.executed_at && ` · exécutée ${new Date(iv.executed_at).toLocaleString("fr-FR")}`}</dd>
              </dl>
              {sim?.inspection_candidates && <div className="info-box">Conduites à inspecter : <b>{sim.inspection_candidates.join(", ")}</b></div>}
              {iv.verification?.found && (() => {
                const follow = list.data?.find((x) => x.source === "field_inspection" && x.anomaly_id === iv.anomaly_id && x.id > iv.id);
                return <div className={iv.verification.found.length ? "info-box" : "warn-box"}>Compte rendu d'inspection : {iv.verification.found.length ? `fuite trouvée sur ${iv.verification.found.join(", ")}` : "aucune fuite trouvée sur les conduites inspectées"}.
                  {follow && <> <a href="#" onClick={(e) => { e.preventDefault(); setParams({ id: String(follow.id) }); }}>Voir la réparation proposée (#{follow.id}) →</a></>}</div>;
              })()}
              {iv.verification?.run_id && (
                <div className={iv.verification.anomaly_persists ? "warn-box" : "info-box"}>
                  Vérification (run #{iv.verification.run_id}) : {iv.verification.anomaly_persists
                    ? "l'anomalie persiste — l'intervention n'a pas résolu le problème."
                    : `aucune anomalie (score max ${fmt(iv.verification.max_score)} < seuil ${fmt(iv.verification.threshold)}) — résultat confirmé par les observations.`}
                </div>
              )}
              {sim?.options && (
                <>
                  <h3 style={{ margin: "12px 0 6px" }}>Interventions comparées par simulation ({sim.pipe_id}, fuite supposée {fmt(sim.leak_lps_assumed)} L/s)</h3>
                  <table>
                    <thead><tr><th>Option</th><th className="num">Perdu {sim.options[0].horizon_days} j (m³)</th><th className="num">Non desservi (m³)</th><th className="num">Coût direct</th><th className="num">Coût équivalent</th></tr></thead>
                    <tbody>{sim.options.map((o: any) => (
                      <tr key={o.option} style={o.recommended ? { background: "#ECFDF5", fontWeight: 600 } : undefined}>
                        <td>{o.label}{o.recommended ? " ✓" : ""}</td><td className="num">{fmt(o.leak_volume_m3_horizon, 0)}</td><td className="num">{fmt(o.unmet_demand_m3_horizon, 0)}</td>
                        <td className="num">{fmt(o.direct_cost_usd, 0)}</td><td className="num">{fmt(o.equivalent_cost_usd, 0)}</td>
                      </tr>))}</tbody>
                  </table>
                </>
              )}
              <h3 style={{ margin: "14px 0 6px" }}>Décision</h3>
              <textarea style={{ width: "100%" }} placeholder="Commentaire (facultatif ; écrire « fausse alarme » en cas de rejet pour clore l'anomalie)" value={comment} onChange={(e) => setComment(e.target.value)} maxLength={2000} />
              <div className="row" style={{ marginTop: 8 }}>
                {iv.status === "proposed" && <>
                  <button className="success" disabled={busy} onClick={() => act(() => api.decide(iv.id, "accept", operator, comment || undefined))}>Accepter (planifier)</button>
                  <button className="danger" disabled={busy} onClick={() => act(() => api.decide(iv.id, "reject", operator, comment || undefined))}>Rejeter</button>
                </>}
                {iv.status === "accepted" && <button className="primary" disabled={busy} onClick={() => act(() => api.execute(iv.id, operator, comment || undefined))}>Déclarer l'intervention exécutée</button>}
                {(iv.status === "executed" || iv.status === "not_confirmed") && iv.intervention_type !== "inspection" && (
                  <button className="primary" disabled={busy || (run?.status === "running" || run?.status === "queued")}
                    onClick={() => act(async () => { const r = await api.verify(iv.id); track(r.run_id); })}>
                    {run && (run.status === "running" || run.status === "queued") ? "Journée de vérification en cours…" : "Lancer la vérification (24 h d'observations)"}</button>
                )}
                <button disabled={busy || !comment.trim()} onClick={() => act(() => api.comment(iv.id, operator, comment.trim()))}>Ajouter le commentaire</button>
              </div>
              <ErrorBox error={err ?? runErr} />
              <h3 style={{ margin: "14px 0 6px" }}>Journal des décisions</h3>
              <ul className="timeline">
                {(iv.feedback ?? []).map((f) => (
                  <li key={f.id} className="op"><b>{f.operator}</b> — {f.decision}{f.comment && <>: « {f.comment} »</>} <span className="muted small-text">· {new Date(f.created_at).toLocaleString("fr-FR")}</span></li>
                ))}
                {(iv.feedback ?? []).length === 0 && <li className="muted">Aucune décision enregistrée.</li>}
              </ul>
            </Card>
          )}
        </div>
        <Card title="Interventions" actions={
          <div className="seg">{[["active", "En cours"], ["closed", "Clôturées"], ["all", "Toutes"]].map(([k, l]) => <button key={k} className={filter === k ? "on" : ""} onClick={() => setFilter(k)}>{l}</button>)}</div>}>
          {!list.data ? <Loading /> : shown.length === 0 ? <Empty>Aucune intervention dans cette vue.</Empty> : (
            <table><tbody>
              {shown.map((x) => (
                <tr key={x.id} className={`selectable ${x.id === id ? "sel" : ""}`} onClick={() => setParams({ id: String(x.id) })}>
                  <td>#{x.id}</td><td>{x.title}<div className="muted small-text">{TYPE_LABEL[x.intervention_type]} · {x.asset_id}{x.anomaly_id ? ` · anomalie #${x.anomaly_id}` : ""}</div></td>
                  <td><Badge value={x.status} /></td>
                </tr>
              ))}
            </tbody></table>
          )}
          <p className="muted small-text">Les dates de décision suivent l'horloge réelle du serveur ; les mesures suivent l'horloge simulée du jumeau.</p>
        </Card>
      </div>
    </>
  );
}
