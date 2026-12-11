import type { Anomaly, Intervention, Network, PriorityRow, Run, Scenario, TwinEvent } from "../types";

const BASE = import.meta.env.VITE_API_URL ?? "";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const body = await res.json();
      msg = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* corps non JSON */
    }
    throw new ApiError(res.status, msg);
  }
  return res.json() as Promise<T>;
}

const post = <T>(path: string, body?: unknown) =>
  request<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

export const api = {
  health: () => request<{ status: string }>("/api/health"),
  dashboard: () => request<any>("/api/dashboard/summary"),
  network: () => request<Network>("/api/network"),
  asset: (id: string) => request<any>(`/api/network/assets/${id}`),
  scenarios: () => request<Scenario[]>("/api/simulation/scenarios"),
  runs: (limit = 50) => request<Run[]>(`/api/simulation/runs?limit=${limit}`),
  run: (id: number) => request<Run>(`/api/simulation/runs/${id}`),
  launchRun: (body: { scenario?: Record<string, unknown>; scenario_id?: number }) =>
    post<Run>("/api/simulation/run", { ...body, run_async: true }),
  saveScenario: (s: Record<string, unknown>) => post<Scenario>("/api/simulation/scenarios", s),
  monitoringCurrent: () => request<any>("/api/monitoring/current"),
  monitoringHistory: (sensor: string, limitRuns = 4) =>
    request<any>(`/api/monitoring/history?sensor_id=${encodeURIComponent(sensor)}&limit_runs=${limitRuns}`),
  anomalies: () => request<Anomaly[]>("/api/anomalies"),
  anomaly: (id: number) => request<Anomaly>(`/api/anomalies/${id}`),
  candidates: (anomalyId?: number) =>
    request<any>(`/api/leaks/candidates${anomalyId ? `?anomaly_id=${anomalyId}` : ""}`),
  detect: (run_id: number) => post<any>("/api/anomalies/detect", { run_id }),
  localize: (run_id: number, zone?: string) => post<any>("/api/leaks/localize", { run_id, zone }),
  risks: () => request<any>("/api/maintenance/risks"),
  priorities: (w: { w_risk: number; w_criticality: number; w_cost: number; crews: number }) =>
    request<{ priorities: PriorityRow[]; formula: string }>(
      `/api/maintenance/priorities?w_risk=${w.w_risk}&w_criticality=${w.w_criticality}&w_cost=${w.w_cost}&crews=${w.crews}`,
    ),
  simulateInterventions: (pipe_id: string, leak_lps: number) =>
    post<any>("/api/maintenance/simulate", { pipe_id, leak_lps }),
  interventions: () => request<Intervention[]>("/api/interventions"),
  createIntervention: (b: Record<string, unknown>) => post<Intervention>("/api/interventions", b),
  decide: (id: number, decision: "accept" | "reject", operator: string, comment?: string) =>
    post<Intervention>(`/api/interventions/${id}/validate`, { decision, operator, comment }),
  execute: (id: number, operator: string, comment?: string) =>
    post<Intervention>(`/api/interventions/${id}/execute`, { operator, comment }),
  verify: (id: number) => post<{ run_id: number }>(`/api/interventions/${id}/verify`),
  comment: (id: number, operator: string, comment: string) =>
    post<Intervention>(`/api/interventions/${id}/comment`, { operator, comment }),
  twinHistory: (assetId?: string, limit = 200) =>
    request<TwinEvent[]>(`/api/digital-twin/history?limit=${limit}${assetId ? `&asset_id=${assetId}` : ""}`),
  metrics: () => request<any>("/api/evaluation/metrics"),
};
