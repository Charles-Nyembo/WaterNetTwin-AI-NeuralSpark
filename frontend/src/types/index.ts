// Contrats d'interface frontend <-> backend (voir docs/api.md)
export type OperationalStatus =
  | "normal" | "suspect" | "affected" | "failed" | "isolated" | "under_repair" | "awaiting_verification";

export interface AssetState {
  operational_status: OperationalStatus;
  risk_score: number | null;
  risk_level: string | null;
  state: Record<string, any>;
  version: number;
}

export interface NetNode extends AssetState {
  id: string;
  node_type: "junction" | "reservoir" | "tank";
  zone: string;
  x: number;
  y: number;
  elevation_m: number;
  base_demand_lps: number;
  attributes: Record<string, any>;
}

export interface NetLink extends AssetState {
  id: string;
  link_type: "pipe" | "pump" | "valve";
  start_node: string;
  end_node: string;
  zone: string;
  length_m: number | null;
  diameter_mm: number | null;
  roughness: number | null;
  material: string | null;
  install_year: number | null;
  attributes: Record<string, any>;
}

export interface SensorInfo {
  id: string;
  asset_id: string;
  measurement_type: string;
  unit: string;
  noise_sd: number;
  health: string;
}

export interface Network {
  nodes: NetNode[];
  links: NetLink[];
  sensors: SensorInfo[];
  zones: Record<string, { label: string; criticality: number }>;
  name: string;
}

export interface Scenario {
  id: number;
  name: string;
  scenario_type: string;
  params: Record<string, any>;
  seed: number;
  duration_h: number;
  is_template: boolean;
}

export interface Anomaly {
  id: number;
  run_id: number;
  detected_at: string;
  anomaly_type: string;
  type_probabilities: Record<string, number>;
  score: number;
  threshold: number;
  severity: "low" | "medium" | "high" | "critical";
  status: string;
  assets: string[];
  evidence: Record<string, any>;
  candidates?: LeakCandidate[];
  interventions?: Intervention[];
}

export interface Run {
  id: number;
  scenario_id: number;
  purpose: string;
  status: "queued" | "running" | "completed" | "failed";
  twin_start: string;
  twin_end: string;
  summary: Record<string, any>;
  quality_report: Record<string, any>;
  detection: Record<string, any>;
  series?: {
    timestamps: string[];
    twin: Record<string, (number | null)[]>;
    observed: Record<string, (number | null)[]>;
    score_window: number[];
    score_instant: number[];
    threshold: number;
  };
  error: string | null;
  scenario: Scenario;
  anomalies: Anomaly[];
  created_at: string;
}

export interface LeakCandidate {
  id: number;
  anomaly_id: number;
  rank: number;
  pipe_id: string;
  probability: number;
  score: number;
  estimated_leak_lps: number;
  in_credible_set: boolean;
  zone?: string;
  material?: string;
  diameter_mm?: number;
  length_m?: number;
}

export interface Feedback {
  id: number;
  operator: string;
  decision: string;
  comment: string | null;
  created_at: string;
}

export interface InterventionOption {
  option: string;
  label: string;
  leak_volume_m3_24h: number;
  leak_volume_m3_horizon: number;
  unmet_demand_m3_horizon: number;
  min_pressure_m: number;
  nodes_below_20m: number;
  direct_cost_usd: number;
  equivalent_cost_usd: number;
  work_duration_h: number;
  removes_leak: boolean;
  recommended: boolean;
  horizon_days: number;
}

export interface Intervention {
  id: number;
  anomaly_id: number | null;
  asset_id: string;
  intervention_type: string;
  status: "proposed" | "accepted" | "rejected" | "executed" | "verified" | "not_confirmed";
  source: string;
  title: string;
  rationale: string | null;
  priority: number | null;
  simulation: Record<string, any>;
  verification: Record<string, any>;
  created_at: string;
  validated_at: string | null;
  executed_at: string | null;
  verified_at: string | null;
  feedback?: Feedback[];
}

export interface TwinEvent {
  id: number;
  twin_time: string;
  created_at: string;
  event_type: string;
  asset_id: string | null;
  run_id: number | null;
  source: string;
  payload: Record<string, any>;
  state_before: Record<string, any> | null;
  state_after: Record<string, any> | null;
}

export interface PriorityRow {
  pipe_id: string;
  rank: number;
  priority: number;
  risk: number;
  risk_score: number;
  leak_probability: number;
  criticality: number;
  cost_usd: number;
  cost_unknown: boolean;
  resource_status: string;
  rationale: string;
  factors: { risk: number; criticality: number; cost: number };
  explanation: { feature: string; label: string; value: number; contribution: number }[];
  zone: string;
  material: string;
  install_year: number;
}
