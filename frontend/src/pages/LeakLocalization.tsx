import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { api } from "../services/api";
import NetworkGraph, { GraphLegend } from "../components/NetworkGraph";
import { Card, Empty, ErrorBox, Loading, dt, fmt, pct } from "../components/ui";

export default function LeakLocalization() {
  const nav = useNavigate();
  const [params, setParams] = useSearchParams();
  const anomalies = useApi(() => api.anomalies());
  const leakAnoms = (anomalies.data ?? []).filter((a) => a.evidence?.localization);
  const aid = Number(params.get("anomaly")) || leakAnoms[0]?.id;
  const cands = useApi(() => (aid ? api.candidates(aid) : Promise.resolve(null)), [aid]);
  const net = useApi(() => api.network());
  const metrics = useApi(() => api.metrics());
  const [sel, setSel] = useState<string | null>(null);
  const [zoneRes, setZoneRes] = useState<any>(null);
  const [zone, setZone] = useState("B");
  const [err, setErr] = useState<string | null>(null);

  const a = cands.data?.anomaly;
  const loc = a?.evidence?.localization;
  const list: any[] = cands.data?.candidates ?? [];
  const probs = Object.fromEntries(list.map((c) => [c.pipe_id, c.probability]));
  const L = metrics.data?.localization;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Localisation des fuites</h1>
          <p>Module indépendant de la détection : pour chacune des 53 conduites candidates, le jumeau simule une fuite (WNTR)
            et compare la signature simulée aux résidus observés (distance pondérée par l'inverse de la covariance des
            capteurs, amplitude et heure de début ajustées). Les conduites sont classées par écart croissant ; la
            probabilité est calibrée et accompagnée d'un ensemble crédible à 90 %. Ce n'est pas une localisation certaine.</p>
        </div>
        {leakAnoms.length > 1 && (
          <select value={aid} onChange={(e) => setParams({ anomaly: e.target.value })}>
            {leakAnoms.map((x) => <option key={x.id} value={x.id}>Anomalie #{x.id} — {dt(x.detected_at)}</option>)}
          </select>
        )}
      </div>
      {!aid ? <Empty>Aucune fuite suspectée. Simulez une fuite dans le <Link to="/simulation">centre de simulation</Link>.</Empty> : (
        <div className="grid g-main">
          <div className="grid" style={{ alignContent: "start" }}>
            <Card title={`Probabilité de fuite par conduite — anomalie #${aid}`}>
              {net.data ? <><NetworkGraph network={net.data} mode="leak" linkValues={probs} selected={sel} onSelect={setSel} height={480} /><GraphLegend mode="leak" /></> : <Loading />}
            </Card>
            {loc && (
              <Card title="Incertitude">
                <div className="grid g3">
                  <div><div className="muted small-text">Ensemble crédible 90 %</div><b>{loc.credible_set_size} conduites</b><div className="mono small-text">{loc.credible_set_90.join(", ")}</div></div>
                  <div><div className="muted small-text">Entropie normalisée</div><b>{fmt(loc.normalized_entropy, 2)}</b><div className="muted small-text">0 = certain, 1 = aucune information</div></div>
                  <div><div className="muted small-text">Indiscernables de la 1ʳᵉ</div><b>{loc.indistinguishable_with_top1.length ? loc.indistinguishable_with_top1.join(", ") : "aucune"}</b></div>
                </div>
                <div className={loc.credible_set_size > 3 || loc.indistinguishable_with_top1.length ? "warn-box" : "info-box"}>{loc.uncertainty_note}</div>
              </Card>
            )}
          </div>
          <div className="grid" style={{ alignContent: "start" }}>
            <Card title="Classement des conduites candidates">
              {!cands.data ? <Loading /> : (
                <div className="scroll" style={{ maxHeight: 420 }}>
                  <table>
                    <thead><tr><th>#</th><th>Conduite</th><th className="num">P</th><th className="num">Δ score</th><th className="num">Fuite est.</th><th></th></tr></thead>
                    <tbody>
                      {list.map((c) => (
                        <tr key={c.id} className={`selectable ${sel === c.pipe_id ? "sel" : ""}`} onClick={() => setSel(c.pipe_id)}>
                          <td>{c.rank}</td>
                          <td><b>{c.pipe_id}</b> <span className="muted small-text">zone {c.zone} · {c.material} Ø{c.diameter_mm}</span></td>
                          <td className="num">{pct(c.probability, 1)}</td>
                          <td className="num">{fmt(c.score - list[0].score, 1)}</td>
                          <td className="num">{fmt(c.estimated_leak_lps, 1)} L/s</td>
                          <td>{c.in_credible_set ? <span className="badge badge-warn">IC 90 %</span> : null}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              {sel && (
                <div className="row" style={{ marginTop: 10 }}>
                  <button className="primary" onClick={() => nav(`/maintenance?pipe=${sel}&lps=${fmt(list.find((c) => c.pipe_id === sel)?.estimated_leak_lps ?? 3, 1).replace(",", ".")}`)}>
                    Simuler les interventions sur {sel}</button>
                  <button onClick={() => nav(`/network?asset=${sel}`)}>Voir l'actif</button>
                </div>
              )}
            </Card>
            {a && (
              <Card title="Relocaliser dans une zone (hypothèse opérateur)">
                <div className="row">
                  <select value={zone} onChange={(e) => setZone(e.target.value)}>{["A", "B", "C", "D"].map((z) => <option key={z}>{z}</option>)}</select>
                  <button onClick={async () => { setErr(null); try { setZoneRes(await api.localize(a.run_id, zone)); } catch (e) { setErr((e as Error).message); } }}>Classer les conduites de la zone {zone}</button>
                </div>
                <ErrorBox error={err} />
                {zoneRes && (
                  <table style={{ marginTop: 8 }}><tbody>
                    {zoneRes.ranking.slice(0, 5).map((r: any) => <tr key={r.pipe_id}><td>{r.rank}</td><td>{r.pipe_id}</td><td className="num">{pct(r.probability, 1)}</td><td className="num">{fmt(r.estimated_leak_lps, 1)} L/s</td></tr>)}
                  </tbody></table>
                )}
              </Card>
            )}
            <Card title="Performance mesurée (fuites test détectées)">
              {!L ? <Loading /> : (
                <table><tbody>
                  <tr><td>Top-1 accuracy</td><td className="num">{pct(L.top1)}</td></tr>
                  <tr><td>Top-3 accuracy</td><td className="num">{pct(L.top3)} <span className="muted small-text">(hasard : {pct(L.random_baseline_top3, 1)})</span></td></tr>
                  <tr><td>Top-5 accuracy</td><td className="num">{pct(L.top5)}</td></tr>
                  <tr><td>Mean Reciprocal Rank</td><td className="num">{fmt(L.mrr, 2)}</td></tr>
                  <tr><td>Couverture de l'ensemble crédible 90 %</td><td className="num">{pct(L.credible90_coverage)}</td></tr>
                  <tr><td>Taille médiane de l'ensemble</td><td className="num">{fmt(L.credible90_median_size, 0)} / {L.candidates}</td></tr>
                  <tr><td className="muted">Fuites test évaluées</td><td className="num muted">{L.n_detected_test_leaks}</td></tr>
                </tbody></table>
              )}
            </Card>
          </div>
        </div>
      )}
    </>
  );
}
