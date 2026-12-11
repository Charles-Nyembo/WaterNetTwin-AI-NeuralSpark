import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { api } from "../services/api";
import SeriesChart, { hourLabel } from "../components/SeriesChart";
import { Badge, Card, Empty, ErrorBox, Loading, TYPE_LABEL, dt, fmt, pct } from "../components/ui";

const ABBR: Record<string, string> = { normal: "N", leak: "F", pump_failure: "P", valve_malfunction: "V", sensor_fault: "C" };

const METHOD_LABEL: Record<string, string> = {
  statistical_threshold: "Seuil statistique (Mahalanobis a_W)", isolation_forest: "Isolation Forest (non supervisé)",
  random_forest: "Random Forest (supervisé)", xgboost: "XGBoost (supervisé)",
};

export default function AnomalyDetection() {
  const [params, setParams] = useSearchParams();
  const list = useApi(() => api.anomalies());
  const id = Number(params.get("id")) || list.data?.[0]?.id;
  const an = useApi(() => (id ? api.anomaly(id) : Promise.resolve(null)), [id]);
  const run = useApi(() => (an.data ? api.run(an.data.run_id) : Promise.resolve(null)), [an.data?.run_id]);
  const metrics = useApi(() => api.metrics());
  const [redetect, setRedetect] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);

  const a = an.data;
  const contrib = a ? Object.entries(a.evidence.contributions ?? {}) as [string, any][] : [];
  const topSensor = contrib[0]?.[1]?.sensor_id as string | undefined;
  const s = run.data?.series;
  const alarmIdx = run.data?.detection?.alarm_idx;
  const chart = s && topSensor ? s.timestamps.map((t, i) => ({ t: hourLabel(t), obs: s.observed[topSensor]?.[i], twin: s.twin[topSensor]?.[i] })) : [];
  const m = metrics.data?.detection;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Détection d'anomalies</h1>
          <p>Résidus e(t) = y(t) − ŷ(t) entre observations validées et prédiction du jumeau ; score multivarié
            a(t) = eᵀΣ⁻¹e (Σ : covariance de Ledoit-Wolf apprise sur des journées normales) moyenné sur une fenêtre de 2 h.
            Une alarme exige 2 pas consécutifs au-dessus du seuil. Le type (fuite, pompe, vanne, capteur) est estimé par
            un classifieur, sans confondre anomalie hydraulique et fuite.</p>
        </div>
      </div>
      <div className="grid g-main">
        <div className="grid" style={{ alignContent: "start" }}>
          <Card title={a ? `Anomalie #${a.id} — ${TYPE_LABEL[a.anomaly_type]}` : "Anomalie"} actions={a && <><Badge value={a.severity} /><Badge value={a.status} /></>}>
            {an.loading && !a ? <Loading /> : !a ? <Empty>Aucune anomalie détectée pour l'instant. Lancez un scénario dans le <Link to="/simulation">centre de simulation</Link>.</Empty> : (
              <div className="grid g2">
                <div>
                  <dl className="kv">
                    <dt>Horodatage</dt><dd>{dt(a.detected_at)}</dd>
                    <dt>Score / seuil</dt><dd>{fmt(a.score)} / {fmt(a.threshold)} (×{fmt(a.score / a.threshold, 1)})</dd>
                    <dt>Actifs concernés</dt><dd>{a.assets.join(", ")}</dd>
                    <dt>Run</dt><dd>#{a.run_id}</dd>
                    <dt>Méthode</dt><dd className="small-text">{a.evidence.method}</dd>
                  </dl>
                  <h3 style={{ margin: "14px 0 6px" }}>Type probable</h3>
                  {Object.entries(a.type_probabilities).sort((x, y) => y[1] - x[1]).map(([k, v]) => (
                    <div key={k} className="row" style={{ marginBottom: 4 }}>
                      <span style={{ width: 170 }}>{TYPE_LABEL[k]}</span>
                      <div className="bar" style={{ flex: 1 }}><span style={{ width: `${v * 100}%` }} /></div>
                      <span className="num" style={{ width: 50 }}>{pct(v)}</span>
                    </div>
                  ))}
                  {a.anomaly_type === "leak" && <div className="info-box">Fuite probable : voir le <Link to="/leaks">classement des conduites candidates</Link>.</div>}
                </div>
                <div>
                  <h3 style={{ marginBottom: 6 }}>Mesures justificatives (contribution au score)</h3>
                  <table>
                    <thead><tr><th>Capteur</th><th className="num">Résidu moyen</th><th>Part</th></tr></thead>
                    <tbody>
                      {contrib.map(([f, c]) => (
                        <tr key={f}><td className="mono">{f}</td><td className="num">{fmt(c.residual, 3)}</td>
                          <td><div className="bar warn"><span style={{ width: `${Math.max(0, c.share) * 100}%` }} /></div></td></tr>
                      ))}
                    </tbody>
                  </table>
                  <p className="muted small-text">Résidu = observé − jumeau (m pour les pressions, L/s pour les débits, m/pas pour les variations de niveau).</p>
                </div>
              </div>
            )}
          </Card>
          {a && s && (
            <Card title={`Justification : ${topSensor} observé vs jumeau, et score a_W(t)`} actions={
              <button className="small" onClick={async () => { setErr(null); try { setRedetect(await api.detect(a.run_id)); } catch (e) { setErr((e as Error).message); } }}>
                Rejouer la détection</button>}>
              <SeriesChart data={chart} height={180} markerX={alarmIdx !== null && alarmIdx !== undefined ? chart[alarmIdx]?.t : undefined}
                series={[{ key: "obs", label: "Observé", color: "#1B6CA8" }, { key: "twin", label: "Jumeau", color: "#14B8A6", dashed: true }]} />
              <SeriesChart data={s.timestamps.map((t, i) => ({ t: hourLabel(t), a: s.score_window[i], i: s.score_instant[i] }))} height={180}
                threshold={s.threshold} series={[{ key: "a", label: "a_W (fenêtre 2 h)", color: "#0B2545" }, { key: "i", label: "a(t) instantané", color: "#94A3B8" }]} />
              {redetect && <div className="info-box">Détection rejouée sur les observations stockées : alarme {redetect.alarm_time ? `à ${hourLabel(redetect.alarm_time)}` : "aucune"} · type {TYPE_LABEL[redetect.type] ?? "—"} · score max {fmt(redetect.max_score)}.</div>}
              <ErrorBox error={err} />
            </Card>
          )}
        </div>
        <div className="grid" style={{ alignContent: "start" }}>
          <Card title="Alertes">
            {!list.data ? <Loading /> : list.data.length === 0 ? <Empty>Aucune alerte.</Empty> : (
              <div className="scroll" style={{ maxHeight: 330 }}>
                <table><tbody>
                  {list.data.map((x) => (
                    <tr key={x.id} className={`selectable ${x.id === id ? "sel" : ""}`} onClick={() => setParams({ id: String(x.id) })}>
                      <td>#{x.id}</td><td>{TYPE_LABEL[x.anomaly_type]}<div className="muted small-text">{dt(x.detected_at)}</div></td>
                      <td><Badge value={x.severity} /></td><td><Badge value={x.status} /></td>
                    </tr>
                  ))}
                </tbody></table>
              </div>
            )}
          </Card>
          <Card title="Évaluation (jeu de test, épisodes indépendants)">
            {!m ? <Loading /> : (
              <>
                <table>
                  <thead><tr><th>Méthode (fenêtres de 2 h)</th><th className="num">Préc.</th><th className="num">Rappel</th><th className="num">F1</th><th className="num">FPR</th></tr></thead>
                  <tbody>{Object.entries(m.window_level_comparison).map(([k, v]: [string, any]) => (
                    <tr key={k}><td>{METHOD_LABEL[k]}</td><td className="num">{fmt(v.precision, 2)}</td><td className="num">{fmt(v.recall, 2)}</td><td className="num">{fmt(v.f1, 2)}</td><td className="num">{pct(v.false_positive_rate, 1)}</td></tr>
                  ))}</tbody>
                </table>
                <h3 style={{ margin: "12px 0 6px" }}>Fuites détectées (alarme système)</h3>
                <table><tbody>{Object.entries(m.leak_by_size).map(([k, v]: [string, any]) => (
                  <tr key={k}><td>{k === "small" ? "Petites" : k === "medium" ? "Moyennes" : "Importantes"} ({v.range_lps[0]}–{v.range_lps[1]} L/s)</td><td className="num">{pct(v.detection_rate)}</td><td className="num muted">délai méd. {fmt(v.median_delay_h)} h</td></tr>
                ))}
                  <tr><td>Journées normales avec fausse alarme</td><td className="num">{pct(m.false_alarm_days_rate, 1)}</td><td className="num muted">n = {m.normal_test_days}</td></tr>
                </tbody></table>
                <h3 style={{ margin: "12px 0 6px" }}>Matrice de confusion ({m.classification.selected})</h3>
                <table className="small-text">
                  <thead><tr><th>réel \ prédit</th>{m.classification.classes.map((c: string) => <th key={c} className="num" title={TYPE_LABEL[c]}>{ABBR[c]}</th>)}</tr></thead>
                  <tbody>{m.classification.models[m.classification.selected].confusion_matrix.map((r: number[], i: number) => (
                    <tr key={i}><td>{ABBR[m.classification.classes[i]]} · {TYPE_LABEL[m.classification.classes[i]]}</td>{r.map((v, j) => <td key={j} className="num" style={{ fontWeight: i === j ? 700 : 400 }}>{v}</td>)}</tr>
                  ))}</tbody>
                </table>
              </>
            )}
          </Card>
        </div>
      </div>
    </>
  );
}
