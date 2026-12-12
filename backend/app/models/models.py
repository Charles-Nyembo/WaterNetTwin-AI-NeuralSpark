"""Modèle de données PostgreSQL (source de vérité ; database/schema.sql en est l'export)."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (JSON, BigInteger, Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer,
                        String, Text, UniqueConstraint, func)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.session import Base

J = JSON().with_variant(JSONB(), "postgresql")
# SQLite only auto-generates integer primary keys when the declared type is
# exactly INTEGER (BigInteger remains suitable for PostgreSQL).
AutoId = BigInteger().with_variant(Integer(), "sqlite")
TS = DateTime(timezone=True)


class NetworkNode(Base):
    __tablename__ = "network_nodes"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    node_type: Mapped[str] = mapped_column(String(16))  # junction | reservoir | tank
    zone: Mapped[str] = mapped_column(String(4))
    x: Mapped[float] = mapped_column(Float)
    y: Mapped[float] = mapped_column(Float)
    elevation_m: Mapped[float] = mapped_column(Float)
    base_demand_lps: Mapped[float] = mapped_column(Float, default=0.0)
    attributes: Mapped[dict] = mapped_column(J, default=dict)
    __table_args__ = (CheckConstraint("node_type in ('junction','reservoir','tank')"),)


class NetworkPipe(Base):
    """Arêtes du graphe : conduites, pompes et vannes."""
    __tablename__ = "network_pipes"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    link_type: Mapped[str] = mapped_column(String(16))  # pipe | pump | valve
    start_node: Mapped[str] = mapped_column(ForeignKey("network_nodes.id"))
    end_node: Mapped[str] = mapped_column(ForeignKey("network_nodes.id"))
    zone: Mapped[str] = mapped_column(String(4))
    length_m: Mapped[float | None] = mapped_column(Float)
    diameter_mm: Mapped[float | None] = mapped_column(Float)
    roughness: Mapped[float | None] = mapped_column(Float)
    material: Mapped[str | None] = mapped_column(String(32))
    install_year: Mapped[int | None] = mapped_column(Integer)
    attributes: Mapped[dict] = mapped_column(J, default=dict)
    __table_args__ = (CheckConstraint("link_type in ('pipe','pump','valve')"),)


class NetworkAsset(Base):
    """Registre des actifs du jumeau : état dynamique s(i,t) de chaque nœud / arête."""
    __tablename__ = "network_assets"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    asset_type: Mapped[str] = mapped_column(String(16))  # junction|reservoir|tank|pipe|pump|valve
    node_id: Mapped[str | None] = mapped_column(ForeignKey("network_nodes.id"))
    link_id: Mapped[str | None] = mapped_column(ForeignKey("network_pipes.id"))
    zone: Mapped[str] = mapped_column(String(4))
    initial_state: Mapped[dict] = mapped_column(J, default=dict)
    state: Mapped[dict] = mapped_column(J, default=dict)
    operational_status: Mapped[str] = mapped_column(String(24), default="normal")
    risk_score: Mapped[float | None] = mapped_column(Float)
    risk_level: Mapped[str | None] = mapped_column(String(16))
    version: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())
    __table_args__ = (CheckConstraint("(node_id is null) <> (link_id is null)"),)


class Sensor(Base):
    __tablename__ = "sensors"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    asset_id: Mapped[str] = mapped_column(ForeignKey("network_assets.id"))
    measurement_type: Mapped[str] = mapped_column(String(16))
    unit: Mapped[str] = mapped_column(String(24))
    noise_sd: Mapped[float] = mapped_column(Float)
    health: Mapped[str] = mapped_column(String(16), default="ok")  # ok | suspect | faulty
    __table_args__ = (CheckConstraint("measurement_type in ('pressure','flow','level','pump_status','valve_status')"),)


class SimulationScenario(Base):
    __tablename__ = "simulation_scenarios"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    scenario_type: Mapped[str] = mapped_column(String(24))
    params: Mapped[dict] = mapped_column(J)
    seed: Mapped[int] = mapped_column(Integer)
    duration_h: Mapped[int] = mapped_column(Integer, default=24)
    is_template: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())
    __table_args__ = (CheckConstraint("scenario_type in ('normal','leak','pump_failure','valve_malfunction','sensor_fault')"),)


class SimulationRun(Base):
    __tablename__ = "simulation_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scenario_id: Mapped[int] = mapped_column(ForeignKey("simulation_scenarios.id"))
    purpose: Mapped[str] = mapped_column(String(24), default="scenario")  # scenario | verification | baseline
    status: Mapped[str] = mapped_column(String(16), default="queued")
    twin_start: Mapped[datetime] = mapped_column(TS)
    twin_end: Mapped[datetime] = mapped_column(TS)
    field_state: Mapped[dict] = mapped_column(J, default=dict)
    summary: Mapped[dict] = mapped_column(J, default=dict)
    quality_report: Mapped[dict] = mapped_column(J, default=dict)
    detection: Mapped[dict] = mapped_column(J, default=dict)
    series: Mapped[dict] = mapped_column(J, default=dict)  # prédictions du jumeau + scores (compact)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(TS)
    __table_args__ = (CheckConstraint("status in ('queued','running','completed','failed')"),)


class SensorReading(Base):
    __tablename__ = "sensor_readings"
    id: Mapped[int] = mapped_column(AutoId, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("simulation_runs.id", ondelete="CASCADE"))
    scenario_id: Mapped[int] = mapped_column(ForeignKey("simulation_scenarios.id"))
    sensor_id: Mapped[str] = mapped_column(ForeignKey("sensors.id"))
    ts: Mapped[datetime] = mapped_column(TS)
    measurement_type: Mapped[str] = mapped_column(String(16))
    value: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(24))
    quality_status: Mapped[str] = mapped_column(String(20))
    origin: Mapped[str] = mapped_column(String(12))  # simulator | perturbed | synthetic
    __table_args__ = (UniqueConstraint("run_id", "sensor_id", "ts", "origin"),
                      Index("ix_readings_sensor_ts", "sensor_id", "ts"),
                      CheckConstraint("origin in ('simulator','perturbed','synthetic')"))


class Anomaly(Base):
    __tablename__ = "anomalies"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("simulation_runs.id", ondelete="CASCADE"))
    detected_at: Mapped[datetime] = mapped_column(TS)
    anomaly_type: Mapped[str] = mapped_column(String(24))
    type_probabilities: Mapped[dict] = mapped_column(J, default=dict)
    score: Mapped[float] = mapped_column(Float)
    threshold: Mapped[float] = mapped_column(Float)
    severity: Mapped[str] = mapped_column(String(12))
    status: Mapped[str] = mapped_column(String(16), default="open")
    assets: Mapped[list] = mapped_column(J, default=list)
    evidence: Mapped[dict] = mapped_column(J, default=dict)
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())
    __table_args__ = (CheckConstraint("status in ('open','acknowledged','resolved','false_positive')"),
                      CheckConstraint("severity in ('low','medium','high','critical')"))


class LeakCandidate(Base):
    __tablename__ = "leak_candidates"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    anomaly_id: Mapped[int] = mapped_column(ForeignKey("anomalies.id", ondelete="CASCADE"))
    rank: Mapped[int] = mapped_column(Integer)
    pipe_id: Mapped[str] = mapped_column(ForeignKey("network_pipes.id"))
    probability: Mapped[float] = mapped_column(Float)
    score: Mapped[float] = mapped_column(Float)
    estimated_leak_lps: Mapped[float] = mapped_column(Float)
    in_credible_set: Mapped[bool] = mapped_column(Boolean)
    __table_args__ = (UniqueConstraint("anomaly_id", "rank"),)


class MaintenanceRisk(Base):
    __tablename__ = "maintenance_risks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    batch_id: Mapped[str] = mapped_column(String(40), index=True)
    computed_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())
    pipe_id: Mapped[str] = mapped_column(ForeignKey("network_pipes.id"))
    risk_score: Mapped[float] = mapped_column(Float)
    risk_class: Mapped[str] = mapped_column(String(12))
    criticality: Mapped[float] = mapped_column(Float)
    cost_usd: Mapped[float] = mapped_column(Float)
    leak_probability: Mapped[float] = mapped_column(Float, default=0.0)
    priority: Mapped[float] = mapped_column(Float)
    rank: Mapped[int] = mapped_column(Integer)
    resource_status: Mapped[str] = mapped_column(String(32))
    rationale: Mapped[str] = mapped_column(Text)
    explanation: Mapped[list] = mapped_column(J, default=list)
    model_name: Mapped[str] = mapped_column(String(32))


class Intervention(Base):
    __tablename__ = "interventions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    anomaly_id: Mapped[int | None] = mapped_column(ForeignKey("anomalies.id", ondelete="SET NULL"))
    asset_id: Mapped[str] = mapped_column(ForeignKey("network_assets.id"))
    intervention_type: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(16), default="proposed")
    source: Mapped[str] = mapped_column(String(16), default="system")
    title: Mapped[str] = mapped_column(String(200))
    rationale: Mapped[str | None] = mapped_column(Text)
    priority: Mapped[float | None] = mapped_column(Float)
    simulation: Mapped[dict] = mapped_column(J, default=dict)
    verification: Mapped[dict] = mapped_column(J, default=dict)
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())
    validated_at: Mapped[datetime | None] = mapped_column(TS)
    executed_at: Mapped[datetime | None] = mapped_column(TS)
    verified_at: Mapped[datetime | None] = mapped_column(TS)
    __table_args__ = (
        CheckConstraint("status in ('proposed','accepted','rejected','executed','verified','not_confirmed')"),
        CheckConstraint("intervention_type in ('inspection','repair','isolate','pressure_reduction','renewal',"
                        "'pump_repair','valve_repair','sensor_recalibration','none')"))


class OperatorFeedback(Base):
    __tablename__ = "operator_feedback"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    intervention_id: Mapped[int] = mapped_column(ForeignKey("interventions.id", ondelete="CASCADE"))
    operator: Mapped[str] = mapped_column(String(80))
    decision: Mapped[str] = mapped_column(String(16))
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())
    __table_args__ = (CheckConstraint("decision in ('accept','reject','comment','executed','verified')"),)


class TwinEvent(Base):
    """Journal d'événements du jumeau : chaque mise à jour est traçable et rejouable."""
    __tablename__ = "twin_events"
    id: Mapped[int] = mapped_column(AutoId, primary_key=True)
    twin_time: Mapped[datetime] = mapped_column(TS)
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())
    event_type: Mapped[str] = mapped_column(String(40))
    asset_id: Mapped[str | None] = mapped_column(ForeignKey("network_assets.id"))
    run_id: Mapped[int | None] = mapped_column(ForeignKey("simulation_runs.id", ondelete="SET NULL"))
    source: Mapped[str] = mapped_column(String(24))
    payload: Mapped[dict] = mapped_column(J, default=dict)
    state_before: Mapped[dict | None] = mapped_column(J)
    state_after: Mapped[dict | None] = mapped_column(J)
    __table_args__ = (Index("ix_twin_events_asset_time", "asset_id", "twin_time"),)


class TwinMeta(Base):
    """État global : configuration opérationnelle du jumeau et état du « terrain » simulé."""
    __tablename__ = "twin_meta"
    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[dict] = mapped_column(J, default=dict)
