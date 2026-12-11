import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useApi, useRunTracker } from "../hooks/useApi";
import { api } from "../services/api";
import NetworkGraph, { GraphLegend } from "../components/NetworkGraph";
import SeriesChart, { hourLabel } from "../components/SeriesChart";
import { Badge, Card, Empty, ErrorBox, Loading, TYPE_LABEL, fmt } from "../components/ui";

type Form = {
  scenario_type: string; pipe_id: string; leak_lps: number; start_h: number; asset_id: string; mode: string;
  sensor_id: string; magnitude: number; seed: string; name: string;
};

const DEFAULT: Form = { scenario_type: "leak", pipe_id: "PB13", leak_lps: 4, start_h: 6, asset_id: "PU1", mode: "stuck_open",
  sensor_id: "S-P-JB05", magnitude: 3, seed: "", name: "" };

const STEPS = ["WNTR (terrain)", "Capteurs virtuels", "Validation", "Jumeau", "Détection IA", "Localisation", "Risque", "Recommandations"];

export default function SimulationCenter() {
  const net = useApi(() => api.network());
  const templates = useApi(() => api.scenarios());
  const [f, setF] = useState<Form>(DEFAULT);
  const [launchErr, setLaunchErr] = useState<string | null>(null);
  const { run, track, error } = useRunTracker();
  const [sensor, setSensor] = useState("S-P-JB08");
  const [saved, setSaved] = useState<string | null>(null);

  const set = (k: keyof Form, v: any) => setF((p) => ({ ...p, [k]: v }));
  const pipes = useMemo(() => net.data?.links.filter((l) => l.link_type === "pipe").map((l) => l.id) ?? [], [net.data]);
  const contSensors = useMemo(() => net.data?.sensors.filter((s) => ["pressure", "flow", "level"].includes(s.measurement_type)) ?? [], [net.data]);

  useEffect(() => {
    if (f.scenario_type === "valve_malfunction" && !["V-D1", "V-BC"].includes(f.asset_id)) set("asset_id", "V-D1");
    if (f.scenario_type === "pump_failure" && !["PU1", "PU2"].includes(f.asset_id)) set("asset_id", "PU1");
    if (f.scenario_type === "sensor_fault" && !["bias", "stuck", "drift"].includes(f.mode)) set("mode", "bias");
    if (f.scenario_type === "valve_malfunction" && !["stuck_open", "stuck_closed"].includes(f.mode)) set("mode", "stuck_open");
  }, [f.scenario_type]); // eslint-disable-line react-hooks/exhaustive-deps

  const body = () => {
    const s: Record<string, unknown> = { scenario_type: f.scenario_type };
    if (f.name) s.name = f.name;
    if (f.seed) s.seed = Number(f.seed);
    if (f.scenario_type !== "normal") s.start_h = f.start_h;
    if (f.scenario_type === "leak") Object.assign(s, { pipe_id: f.pipe_id, leak_lps: f.leak_lps });
    if (f.scenario_type === "pump_failure") s.asset_id = f.asset_id;
    if (f.scenario_type === "valve_malfunction") Object.assign(s, { asset_id: f.asset_id, mode: f.mode });
    if (f.scenario_type === "sensor_fault") Object.assign(s, { sensor_id: f.sensor_id, mode: f.mode, magnitude: f.magnitude });
    return s;
  };

  const launch = async (scenario_id?: number) => {
    setLaunchErr(null);
    try {
      const r = await api.launchRun(scenario_id ? { scenario_id } : { scenario: body() });
      track(r.id);
    } catch (e) {
      setLaunchErr((e as Error).message);
    }
  };
  const save = async () => {
    try {
      const s = await api.saveScenario({ ...body(), name: f.name || undefined });
      setSaved(`Scénario #${s.id} enregistré (graine ${s.seed})`);
      templates.reload();
    } catch (e) {
      setLaunchErr((e as Error).message);
    }
  };

  const busy = run && (run.status === "queued" || run.status === "running");
  const done = run?.status === "completed" ? run : null;
  const s = done?.series;
  const chart = s ? s.timestamps.map((t, i) => ({ t: hourLabel(t), obs: s.observed[sensor]?.[i], twin: s.twin[sensor]?.[i] })) : [];
  const unit = net.data?.sensors.find((x) => x.id === sensor)?.unit;
  const alarm = done?.detection?.alarm_idx;
  const hf = done?.summary?.hydraulics_field, ht = done?.summary?.hydraulics_twin;

  if (!net.data) return <Loading what="du réseau" />;
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Centre de simulation</h1>
          <p>Le simulateur WNTR joue le rôle du réseau « terrain » : il reproduit une journée (24 h, pas de 30 min) avec
            incertitudes de demande et de rugosité, plus le défaut choisi. Le jumeau ne reçoit que les mesures bruitées des
            capteurs et doit retrouver le défaut. Chaque scénario est reproductible (graine).</p>
        </div>
      </div>
      <div className="grid g-main">
        <div className="grid" style={{ alignContent: "start" }}>
          <Card title="Configurer un scénario">
            <div className="form-row">
              <label className="field">Type
                <select value={f.scenario_type} onChange={(e) => set("scenario_type", e.target.value)}>
                  {["normal", "leak", "pump_failure", "valve_malfunction", "sensor_fault"].map((t) => <option key={t} value={t}>{TYPE_LABEL[t]}</option>)}
                </select>
              </label>
              {f.scenario_type === "leak" && <>
                <label className="field">Conduite (ou clic sur le graphe)
                  <select value={f.pipe_id} onChange={(e) => set("pipe_id", e.target.value)}>
                    {pipes.map((p) => <option key={p}>{p}</option>)}
                  </select>
                </label>
                <label className="field">Débit de fuite à pression nominale : {fmt(f.leak_lps)} L/s
                  <input type="range" min={0.5} max={15} step={0.5} value={f.leak_lps} onChange={(e) => set("leak_lps", Number(e.target.value))} />
                  <span className="muted">{f.leak_lps < 2.5 ? "petite" : f.leak_lps < 6 ? "moyenne" : "importante"} · demande moyenne du réseau ≈ 44 L/s</span>
                </label>
              </>}
              {f.scenario_type === "pump_failure" && (
                <label className="field">Pompe
                  <select value={f.asset_id} onChange={(e) => set("asset_id", e.target.value)}><option>PU1</option><option>PU2</option></select>
                </label>
              )}
              {f.scenario_type === "valve_malfunction" && <>
                <label className="field">Vanne
                  <select value={f.asset_id} onChange={(e) => set("asset_id", e.target.value)}><option value="V-D1">V-D1 (PRV zone D)</option><option value="V-BC">V-BC (sectionnement B-C)</option></select>
                </label>
                <label className="field">Dysfonctionnement
                  <select value={f.mode} onChange={(e) => set("mode", e.target.value)}><option value="stuck_open">bloquée ouverte</option><option value="stuck_closed">bloquée fermée</option></select>
                </label>
              </>}
              {f.scenario_type === "sensor_fault" && <>
                <label className="field">Capteur
                  <select value={f.sensor_id} onChange={(e) => set("sensor_id", e.target.value)}>{contSensors.map((x) => <option key={x.id}>{x.id}</option>)}</select>
                </label>
                <label className="field">Défaut
                  <select value={f.mode} onChange={(e) => set("mode", e.target.value)}><option value="bias">biais</option><option value="drift">dérive</option><option value="stuck">figé</option></select>
                </label>
                <label className="field">Amplitude
                  <input type="number" step={0.5} value={f.magnitude} onChange={(e) => set("magnitude", Number(e.target.value))} />
                </label>
              </>}
              {f.scenario_type !== "normal" && (
                <label className="field">Début (h)
                  <input type="number" min={0} max={23.5} step={0.5} value={f.start_h} onChange={(e) => set("start_h", Number(e.target.value))} />
                </label>
              )}
              <label className="field">Graine (optionnelle)
                <input value={f.seed} placeholder="aléatoire" onChange={(e) => set("seed", e.target.value.replace(/\D/g, ""))} />
              </label>
              <label className="field">Nom (optionnel)
                <input value={f.name} maxLength={120} onChange={(e) => set("name", e.target.value)} />
              </label>
            </div>
            <div className="row" style={{ marginTop: 12 }}>
              <button className="primary" disabled={!!busy} onClick={() => launch()}>{busy ? "Simulation en cours…" : "Lancer la journée simulée"}</button>
              <button disabled={!!busy} onClick={save}>Enregistrer comme modèle</button>
              {saved && <span className="muted small-text">{saved}</span>}
            </div>
            <ErrorBox error={launchErr ?? error} />
          </Card>
          <Card title="Scénarios enregistrés">
            {!templates.data ? <Loading /> : (
              <table><tbody>
                {templates.data.map((t) => (
                  <tr key={t.id}>
                    <td>{t.name}<div className="muted small-text">{TYPE_LABEL[t.scenario_type]} · graine {t.seed}</div></td>
                    <td className="num"><button className="small" disabled={!!busy} onClick={() => launch(t.id)}>Lancer</button></td>
                  </tr>
                ))}
              </tbody></table>
            )}
          </Card>
        </div>
        <div className="grid" style={{ alignContent: "start" }}>
          <Card title={run ? `Run #${run.id} — ${run.scenario?.name ?? ""}` : "Exécution"} actions={run && <Badge value={run.status} />}>
            {!run ? <Empty>Configurez puis lancez un scénario.</Empty> : (
              <>
                <div className="steps">
                  {STEPS.map((st, i) => <span key={st} className={`step ${run.status === "completed" ? "done" : run.status === "running" && i === 0 ? "cur" : ""}`}>{st}</span>)}
                </div>
                {done && (
                  <dl className="kv">
                    <dt>Période du jumeau</dt><dd>{hourLabel(done.twin_start)} → {hourLabel(done.twin_end)}</dd>
                    <dt>Qualité des données</dt><dd>{Object.entries(done.quality_report.counts ?? {}).map(([k, v]) => `${k} ${v}`).join(" · ")}</dd>
                    <dt>Détection</dt><dd>{alarm !== null && alarm !== undefined
                      ? <>Alarme à {hourLabel(s!.timestamps[alarm])} — <b>{TYPE_LABEL[done.detection.type]}</b> · <Link to={`/anomalies?id=${done.anomalies[0]?.id}`}>voir l'anomalie</Link></>
                      : <>Aucune alarme (score max {fmt(done.detection.max_score)} / seuil {fmt(done.detection.threshold)})</>}</dd>
                    {done.anomalies[0]?.anomaly_type === "leak" && <><dt>Localisation</dt><dd><Link to="/leaks">classement des conduites candidates →</Link></dd></>}
                  </dl>
                )}
              </>
            )}
          </Card>
          {done && (
            <Card title="Comparaison terrain simulé / jumeau (moyennes sur 24 h)">
              <table>
                <thead><tr><th></th><th className="num">Terrain (vérité WNTR)</th><th className="num">Jumeau (modèle nominal)</th></tr></thead>
                <tbody>
                  <tr><td>Débit produit (L/s)</td><td className="num">{fmt(hf.supply_lps_mean, 2)}</td><td className="num">{fmt(ht.supply_lps_mean, 2)}</td></tr>
                  <tr><td>Demande desservie (L/s)</td><td className="num">{fmt(hf.demand_lps_mean, 2)}</td><td className="num">{fmt(ht.demand_lps_mean, 2)}</td></tr>
                  <tr><td>Pression moyenne (m)</td><td className="num">{fmt(hf.pressure_mean_m, 2)}</td><td className="num">{fmt(ht.pressure_mean_m, 2)}</td></tr>
                  <tr><td>Pression minimale (m)</td><td className="num">{fmt(hf.pressure_min_m, 2)}</td><td className="num">{fmt(ht.pressure_min_m, 2)}</td></tr>
                  <tr><td>Niveau final T1 / T2 (m)</td><td className="num">{fmt(hf.tank_levels_end_m.T1, 2)} / {fmt(hf.tank_levels_end_m.T2, 2)}</td><td className="num">{fmt(ht.tank_levels_end_m.T1, 2)} / {fmt(ht.tank_levels_end_m.T2, 2)}</td></tr>
                </tbody>
              </table>
              <p className="muted small-text">La colonne « terrain » est la vérité du simulateur : elle sert à l'évaluation et n'est jamais transmise au jumeau.</p>
            </Card>
          )}
        </div>
      </div>
      {done && s && (
        <div className="grid g2" style={{ marginTop: 16 }}>
          <Card title="Impact hydraulique : écart de pression terrain − jumeau (seconde moitié de journée)">
            <NetworkGraph network={net.data} mode="delta" nodeValues={done.summary.pressure_delta_truth_m} height={380}
              highlight={done.scenario.params.pipe_id ? [done.scenario.params.pipe_id] : []} />
            <GraphLegend mode="delta" />
          </Card>
          <Card title="Variations hydrauliques observées" actions={
            <select value={sensor} onChange={(e) => setSensor(e.target.value)}>
              {net.data.sensors.map((x) => <option key={x.id}>{x.id}</option>)}
            </select>}>
            <SeriesChart data={chart} unit={unit} height={170} markerX={alarm !== null && alarm !== undefined ? chart[alarm]?.t : undefined}
              series={[{ key: "obs", label: "Observé (validé)", color: "#1B6CA8" }, { key: "twin", label: "Jumeau (normal)", color: "#14B8A6", dashed: true }]} />
            <SeriesChart data={s.timestamps.map((t, i) => ({ t: hourLabel(t), a: s.score_window[i] }))} height={170} threshold={s.threshold}
              series={[{ key: "a", label: "Score a_W(t)", color: "#0B2545" }]} />
          </Card>
        </div>
      )}
      {!done && net.data && (
        <Card title="Choisir une conduite sur le graphe" className="" >
          <NetworkGraph network={net.data} selected={f.scenario_type === "leak" ? f.pipe_id : null} height={360}
            onSelect={(id) => { if (pipes.includes(id)) setF((p) => ({ ...p, scenario_type: "leak", pipe_id: id })); }} />
        </Card>
      )}
    </>
  );
}
