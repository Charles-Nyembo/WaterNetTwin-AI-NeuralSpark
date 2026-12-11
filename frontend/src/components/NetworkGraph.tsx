import { useMemo } from "react";
import type { Network, NetLink, NetNode } from "../types";
import { COLORS } from "./ui";

export type ColorMode = "status" | "risk" | "delta" | "leak";

interface Props {
  network: Network;
  selected?: string | null;
  onSelect?: (id: string) => void;
  mode?: ColorMode;
  /** valeurs par nœud (mode delta : écart de pression en m) */
  nodeValues?: Record<string, number>;
  /** probabilités de fuite par conduite (mode leak) */
  linkValues?: Record<string, number>;
  highlight?: string[];
  height?: number;
}

const ZONE_FILL: Record<string, string> = { A: "#1B6CA8", B: "#14B8A6", C: "#6366F1", D: "#64748B" };

function statusColor(s: string) {
  switch (s) {
    case "failed": return COLORS.crit;
    case "suspect": return COLORS.warn;
    case "affected": return "#FB923C";
    case "isolated": return "#94A3B8";
    case "under_repair":
    case "awaiting_verification": return "#8B5CF6";
    default: return "#7FA7C9";
  }
}

function riskColor(r: number | null) {
  if (r === null || r === undefined) return "#CBD5E1";
  if (r >= 0.3) return COLORS.crit;
  if (r >= 0.15) return COLORS.warn;
  if (r >= 0.07) return "#FACC15";
  return COLORS.turquoise;
}

function deltaColor(v: number | undefined) {
  if (v === undefined) return "#CBD5E1";
  const a = Math.min(1, Math.abs(v) / 1.0);
  if (v < 0) return `rgba(220, 38, 38, ${0.15 + 0.85 * a})`;
  return `rgba(27, 108, 168, ${0.15 + 0.85 * a})`;
}

export default function NetworkGraph({ network, selected, onSelect, mode = "status", nodeValues, linkValues,
  highlight = [], height = 520 }: Props) {
  const { nodes, links } = network;
  const byId = useMemo(() => Object.fromEntries(nodes.map((n) => [n.id, n])), [nodes]);
  const sensorAssets = useMemo(() => new Set(network.sensors.map((s) => s.asset_id)), [network.sensors]);
  const xs = nodes.map((n) => n.x), ys = nodes.map((n) => n.y);
  const pad = 180;
  const minX = Math.min(...xs) - pad, maxX = Math.max(...xs) + pad;
  const minY = Math.min(...ys) - pad, maxY = Math.max(...ys) + pad;
  const W = maxX - minX, H = maxY - minY;
  const tx = (x: number) => x - minX;
  const ty = (y: number) => maxY - y; // axe y vers le haut

  const zones = useMemo(() => {
    const out: Record<string, { x0: number; x1: number; y0: number; y1: number }> = {};
    nodes.forEach((n) => {
      const z = (out[n.zone] ??= { x0: n.x, x1: n.x, y0: n.y, y1: n.y });
      z.x0 = Math.min(z.x0, n.x); z.x1 = Math.max(z.x1, n.x); z.y0 = Math.min(z.y0, n.y); z.y1 = Math.max(z.y1, n.y);
    });
    return out;
  }, [nodes]);

  const linkColor = (l: NetLink) => {
    if (mode === "risk" && l.link_type === "pipe") return riskColor(l.risk_score);
    if (mode === "leak" && l.link_type === "pipe") {
      const p = linkValues?.[l.id];
      return p ? `rgba(245, 158, 11, ${0.3 + 0.7 * Math.min(1, p * 2.5)})` : "#CBD5E1";
    }
    return statusColor(l.operational_status);
  };
  const linkWidth = (l: NetLink) => {
    const base = l.diameter_mm ? 6 + l.diameter_mm / 22 : 10;
    if (mode === "leak" && linkValues?.[l.id]) return base + 30 * Math.min(1, linkValues[l.id] * 2);
    if (l.operational_status === "suspect" && mode === "status") return base + 10;
    return base;
  };
  const nodeColor = (n: NetNode) => {
    if (mode === "delta") return deltaColor(nodeValues?.[n.id]);
    if (n.operational_status !== "normal") return statusColor(n.operational_status);
    return n.node_type === "junction" ? "#FFFFFF" : COLORS.hydro;
  };

  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", height }} className="netgraph" role="img"
      aria-label="Graphe du réseau hydraulique">
      {Object.entries(zones).map(([z, b]) => (
        <g key={z}>
          <rect x={tx(b.x0) - 85} y={ty(b.y1) - 85} width={b.x1 - b.x0 + 170} height={b.y1 - b.y0 + 170}
            rx={60} fill={ZONE_FILL[z]} opacity={0.06} stroke={ZONE_FILL[z]} strokeOpacity={0.25} strokeDasharray="20 14" strokeWidth={4} />
          <text x={tx(b.x0) - 80} y={ty(b.y1) - 105} className="zone-label" fill={ZONE_FILL[z]}>
            Zone {z} · {network.zones[z]?.label}
          </text>
        </g>
      ))}
      {links.map((l) => {
        const a = byId[l.start_node], b = byId[l.end_node];
        if (!a || !b) return null;
        const sel = selected === l.id || highlight.includes(l.id);
        const isolated = l.operational_status === "isolated";
        // pompes en parallèle : décalage pour les distinguer
        const off = l.link_type === "pump" ? (l.id === "PU1" ? -70 : 70) : 0;
        const x1 = tx(a.x), y1 = ty(a.y) + off, x2 = tx(b.x), y2 = ty(b.y) + off;
        const mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
        return (
          <g key={l.id} onClick={() => onSelect?.(l.id)} className="clickable">
            <title>{`${l.id} (${l.link_type}) — ${l.operational_status}`}</title>
            {sel && <line x1={x1} y1={y1} x2={x2} y2={y2} stroke={COLORS.deep} strokeWidth={linkWidth(l) + 18} opacity={0.25} strokeLinecap="round" />}
            <line x1={x1} y1={y1} x2={x2} y2={y2} stroke={linkColor(l)} strokeWidth={linkWidth(l)}
              strokeDasharray={isolated ? "30 20" : undefined} strokeLinecap="round" />
            <line x1={x1} y1={y1} x2={x2} y2={y2} stroke="transparent" strokeWidth={50} />
            {l.link_type === "pump" && (
              <g transform={`translate(${mx},${my})`}>
                <circle r={46} fill={l.operational_status === "failed" ? COLORS.crit : COLORS.deep} />
                <path d="M-18,-24 L26,0 L-18,24 Z" fill="#fff" />
              </g>
            )}
            {l.link_type === "valve" && (
              <g transform={`translate(${mx},${my})`}>
                <path d="M-40,-30 L40,30 L40,-30 L-40,30 Z" fill={l.operational_status === "normal" ? COLORS.turquoise : COLORS.warn}
                  stroke={COLORS.deep} strokeWidth={6} />
              </g>
            )}
            {(sel || (mode === "leak" && (linkValues?.[l.id] ?? 0) > 0.05)) && l.link_type === "pipe" && (
              <text x={mx} y={my - 30} className="link-label">{l.id}</text>
            )}
          </g>
        );
      })}
      {nodes.map((n) => {
        const x = tx(n.x), y = ty(n.y);
        const sel = selected === n.id || highlight.includes(n.id);
        const instrumented = sensorAssets.has(n.id);
        return (
          <g key={n.id} onClick={() => onSelect?.(n.id)} className="clickable">
            <title>{`${n.id} (${n.node_type}) — ${n.operational_status}`}</title>
            {instrumented && <circle cx={x} cy={y} r={58} fill="none" stroke={COLORS.turquoise} strokeWidth={10} />}
            {n.node_type === "junction" && (
              <circle cx={x} cy={y} r={sel ? 44 : 32} fill={nodeColor(n)} stroke={sel ? COLORS.deep : COLORS.hydro} strokeWidth={sel ? 14 : 9} />
            )}
            {n.node_type === "tank" && (
              <rect x={x - 60} y={y - 60} width={120} height={120} rx={16} fill={nodeColor(n)} stroke={COLORS.deep} strokeWidth={sel ? 16 : 8} />
            )}
            {n.node_type === "reservoir" && (
              <path d={`M${x - 80},${y - 50} L${x + 80},${y - 50} L${x + 60},${y + 60} L${x - 60},${y + 60} Z`}
                fill={COLORS.deep} stroke={sel ? COLORS.turquoise : COLORS.deep} strokeWidth={12} />
            )}
            {(n.node_type !== "junction" || sel) && (
              <text x={x} y={y + (n.node_type === "junction" ? -60 : -85)} textAnchor="middle" className="node-label">{n.id}</text>
            )}
          </g>
        );
      })}
    </svg>
  );
}

export function GraphLegend({ mode }: { mode: ColorMode }) {
  const items: [string, string, string?][] =
    mode === "risk"
      ? [["Vulnérabilité faible", COLORS.turquoise], ["Modérée", "#FACC15"], ["Élevée", COLORS.warn], ["Très élevée", COLORS.crit]]
      : mode === "delta"
        ? [["Baisse de pression (terrain − jumeau)", COLORS.crit], ["Hausse de pression", COLORS.hydro]]
        : mode === "leak"
          ? [["Probabilité de fuite (épaisseur)", COLORS.warn]]
          : [["Normal", "#7FA7C9"], ["Suspect", COLORS.warn], ["Affecté", "#FB923C"], ["Défaillant", COLORS.crit],
             ["Intervention en cours / à vérifier", "#8B5CF6"], ["Sectionné", "#94A3B8", "dash"]];
  return (
    <div className="legend">
      {items.map(([l, c, d]) => (
        <span key={l}><i style={{ background: c, borderStyle: d ? "dashed" : undefined }} />{l}</span>
      ))}
      <span><i className="ring" />Nœud instrumenté (capteur)</span>
    </div>
  );
}
