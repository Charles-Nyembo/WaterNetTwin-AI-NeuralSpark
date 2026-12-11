import type { ReactNode } from "react";

export const COLORS = {
  deep: "#0B2545",
  hydro: "#1B6CA8",
  turquoise: "#14B8A6",
  gray: "#64748B",
  light: "#E2E8F0",
  warn: "#F59E0B",
  crit: "#DC2626",
  ok: "#10B981",
};

export const STATUS_LABEL: Record<string, string> = {
  normal: "Normal",
  suspect: "Suspect",
  affected: "Affecté",
  failed: "Défaillant",
  isolated: "Sectionné",
  under_repair: "Intervention planifiée",
  awaiting_verification: "À vérifier",
  proposed: "Proposée",
  accepted: "Validée (planifiée)",
  rejected: "Rejetée",
  executed: "Exécutée — à vérifier",
  verified: "Vérifiée",
  not_confirmed: "Non confirmée",
  open: "Ouverte",
  resolved: "Résolue",
  false_positive: "Fausse alarme",
  acknowledged: "Prise en compte",
  completed: "Terminé",
  running: "En cours",
  queued: "En file",
  failed_run: "Échec",
  low: "Faible",
  medium: "Moyenne",
  high: "Élevée",
  critical: "Critique",
};

export const TYPE_LABEL: Record<string, string> = {
  normal: "Fonctionnement normal",
  leak: "Fuite",
  pump_failure: "Défaillance de pompe",
  valve_malfunction: "Anomalie de vanne",
  sensor_fault: "Défaillance de capteur",
  inspection: "Inspection",
  repair: "Réparation",
  isolate: "Sectionnement",
  pressure_reduction: "Gestion de pression",
  renewal: "Renouvellement",
  pump_repair: "Réparation pompe",
  valve_repair: "Réparation vanne",
  sensor_recalibration: "Recalibrage capteur",
};

const TONE: Record<string, string> = {
  normal: "ok", verified: "ok", resolved: "ok", completed: "ok", low: "info",
  suspect: "warn", affected: "warn", medium: "warn", proposed: "info", accepted: "info",
  awaiting_verification: "info", executed: "info", under_repair: "info", queued: "muted", running: "info",
  failed: "crit", critical: "crit", high: "crit", not_confirmed: "crit", open: "warn",
  isolated: "muted", rejected: "muted", false_positive: "muted",
};

export function Badge({ value, label }: { value: string; label?: string }) {
  const tone = TONE[value] ?? "muted";
  return <span className={`badge badge-${tone}`}>{label ?? STATUS_LABEL[value] ?? TYPE_LABEL[value] ?? value}</span>;
}

export function Card({ title, actions, children, className }: {
  title?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string;
}) {
  return (
    <section className={`card ${className ?? ""}`}>
      {(title || actions) && (
        <header className="card-head">
          <h3>{title}</h3>
          <div className="card-actions">{actions}</div>
        </header>
      )}
      <div className="card-body">{children}</div>
    </section>
  );
}

export function Kpi({ label, value, unit, tone, hint }: {
  label: string; value: ReactNode; unit?: string; tone?: "ok" | "warn" | "crit" | "info"; hint?: string;
}) {
  return (
    <div className={`kpi ${tone ? `kpi-${tone}` : ""}`} title={hint}>
      <div className="kpi-label">{label}</div>
      <div className="kpi-value">
        {value}
        {unit && <span className="kpi-unit"> {unit}</span>}
      </div>
    </div>
  );
}

export function Loading({ what }: { what?: string }) {
  return <div className="muted pad">Chargement{what ? ` ${what}` : ""}…</div>;
}

export function ErrorBox({ error }: { error: string | null }) {
  if (!error) return null;
  return <div className="error-box">Erreur : {error}</div>;
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty">{children}</div>;
}

export const fmt = (v: number | null | undefined, d = 1) =>
  v === null || v === undefined || Number.isNaN(v) ? "—" : v.toLocaleString("fr-FR", { maximumFractionDigits: d, minimumFractionDigits: d });

export const pct = (v: number | null | undefined, d = 0) =>
  v === null || v === undefined ? "—" : `${(v * 100).toLocaleString("fr-FR", { maximumFractionDigits: d })} %`;

export const dt = (s: string | null | undefined) =>
  s ? new Date(s).toLocaleString("fr-FR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit", timeZone: "UTC" }) : "—";
