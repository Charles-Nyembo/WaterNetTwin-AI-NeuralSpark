import { Fragment, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { api } from "../services/api";
import NetworkGraph, { ColorMode, GraphLegend } from "../components/NetworkGraph";
import { Badge, Card, ErrorBox, Loading, dt, fmt } from "../components/ui";
import SeriesChart, { hourLabel } from "../components/SeriesChart";

const STATE_LABELS: Record<string, string> = {
  pressure_obs: "Pression observée (m)", pressure_twin: "Pression jumeau (m)", pressure_residual: "Résidu de pression (m)",
  flow_obs: "Débit observé (L/s)", flow_twin: "Débit jumeau (L/s)", flow_residual: "Résidu de débit (L/s)",
  level_obs: "Niveau observé (m)", level_twin: "Niveau jumeau (m)", level_residual: "Résidu de niveau (m)",
  pump_on_obs: "Pompe en marche (mesuré)", pump_on_twin: "Pompe en marche (programme)",
  valve_state_obs: "État vanne (commande)", pressure_twin_estimate: "Pression estimée par le jumeau (m)",
  nominal_pressure_m: "Pression nominale (m)", leak_probability: "Probabilité de fuite", inspection: "Inspection",
  intervention_status: "Intervention", intervention_type: "Type d'intervention", last_repair: "Dernière réparation",
};

export default function NetworkTwin() {
  const [params, setParams] = useSearchParams();
  const selected = params.get("asset");
  const [mode, setMode] = useState<ColorMode>("status");
  const net = useApi(() => api.network());
  const asset = useApi(() => (selected ? api.asset(selected) : Promise.resolve(null)), [selected]);
  const hist = useApi(() => (selected ? api.twinHistory(selected, 30) : Promise.resolve([])), [selected]);
  const sensorId = asset.data?.sensors?.[0]?.id as string | undefined;
  const series = useApi(() => (sensorId ? api.monitoringHistory(sensorId, 4) : Promise.resolve(null)), [sensorId]);

  if (net.error) return <ErrorBox error={net.error} />;
  if (!net.data) return <Loading what="du réseau" />;
  const select = (id: string) => setParams({ asset: id });
  const a = asset.data;
  const chart = series.data?.points.map((p: any) => ({ t: hourLabel(p.ts), obs: p.observed, twin: p.twin })) ?? [];

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Jumeau numérique du réseau</h1>
          <p>Graphe G = (V, E) : {net.data.nodes.length} nœuds (jonctions, bâche, réservoirs) et {net.data.links.length} arêtes
            (conduites, pompes, vannes) réparties en 4 zones. Cliquez sur un actif pour consulter son état dynamique s(i,t),
            ses mesures et son historique.</p>
        </div>
        <div className="seg">
          {([["status", "État"], ["risk", "Vulnérabilité"]] as const).map(([m, l]) => (
            <button key={m} className={mode === m ? "on" : ""} onClick={() => setMode(m)}>{l}</button>
          ))}
        </div>
      </div>
      <div className="grid g-main">
        <Card>
          <NetworkGraph network={net.data} selected={selected} onSelect={select} mode={mode} height={620} />
          <GraphLegend mode={mode} />
        </Card>
        <div className="grid" style={{ alignContent: "start" }}>
          <Card title={a ? `${a.id} · ${a.asset_type}` : "Sélectionnez un actif"}
            actions={a && <Badge value={a.operational_status} />}>
            {!a ? <div className="muted">Cliquez un nœud, une conduite, une pompe ou une vanne sur le graphe.</div> : (
              <>
                <dl className="kv">
                  <dt>Zone</dt><dd>{a.zone} — {net.data.zones[a.zone]?.label}</dd>
                  {a.link && <>
                    <dt>Extrémités</dt><dd>{a.link.start_node} → {a.link.end_node}</dd>
                    {a.link.length_m && <><dt>Longueur / Ø</dt><dd>{fmt(a.link.length_m, 0)} m / {fmt(a.link.diameter_mm, 0)} mm</dd></>}
                    {a.link.material && <><dt>Matériau / pose</dt><dd>{a.link.material} / {a.link.install_year} <span className="muted">(synthétique)</span></dd></>}
                    {a.link.roughness && <><dt>Rugosité H-W</dt><dd>{fmt(a.link.roughness, 0)}</dd></>}
                    {a.link.attributes?.valve_type && <><dt>Vanne</dt><dd>{a.link.attributes.valve_type} (consigne {a.link.attributes.setting})</dd></>}
                    {a.link.attributes?.schedule && <><dt>Programme</dt><dd>{a.link.attributes.schedule}</dd></>}
                  </>}
                  {a.node && <>
                    <dt>Cote</dt><dd>{fmt(a.node.elevation_m)} m</dd>
                    {a.node.base_demand_lps > 0 && <><dt>Demande de base</dt><dd>{fmt(a.node.base_demand_lps, 2)} L/s</dd></>}
                  </>}
                  {a.risk_score !== null && <><dt>Vulnérabilité (1 an)</dt><dd>{fmt(a.risk_score * 100, 0)} % <Badge value={a.risk_level === "high" ? "high" : a.risk_level === "medium" ? "medium" : "low"} label={a.risk_level} /></dd></>}
                  <dt>Version d'état</dt><dd>v{a.version}</dd>
                  <dt>Capteurs</dt><dd>{a.sensors.length ? a.sensors.map((s: any) => `${s.id} (${s.health})`).join(", ") : "aucun (état estimé par le jumeau)"}</dd>
                </dl>
                <h3 style={{ margin: "14px 0 6px" }}>État courant</h3>
                <dl className="kv">
                  {Object.entries(a.state ?? {}).filter(([k]) => k !== "last_obs_ts" && k !== "anomaly" && k !== "field_note").map(([k, v]) => (
                    <Fragment key={k}><dt>{STATE_LABELS[k] ?? k}</dt><dd>{typeof v === "number" ? fmt(v as number, 3) : String(v)}</dd></Fragment>
                  ))}
                  {a.state?.anomaly && <><dt>Anomalie</dt><dd>#{a.state.anomaly.id} ({a.state.anomaly.type})</dd></>}
                </dl>
              </>
            )}
          </Card>
          {sensorId && (
            <Card title={`Mesures ${sensorId} — observé vs jumeau`}>
              <SeriesChart data={chart} height={200} series={[{ key: "obs", label: "Observé (validé)", color: "#1B6CA8" }, { key: "twin", label: "Prédiction du jumeau", color: "#14B8A6", dashed: true }]} />
            </Card>
          )}
          {a && (
            <Card title="Historique de l'actif (événements du jumeau)">
              <ul className="timeline scroll" style={{ maxHeight: 260 }}>
                {(hist.data ?? []).map((e) => (
                  <li key={e.id} className={e.source === "operator" ? "op" : e.source === "ai" ? "ai" : ""}>
                    <b>{e.event_type}</b> <span className="muted">· {e.source} · {dt(e.twin_time)}</span>
                    {e.state_after && Object.keys(e.state_after).length > 0 && (
                      <div className="mono muted">{Object.entries(e.state_after).filter(([k]) => !k.endsWith("_twin")).slice(0, 4).map(([k, v]) => `${k}=${typeof v === "object" ? JSON.stringify(v) : v}`).join(" · ")}</div>
                    )}
                  </li>
                ))}
                {hist.data?.length === 0 && <li className="muted">Aucun événement.</li>}
              </ul>
            </Card>
          )}
        </div>
      </div>
    </>
  );
}
