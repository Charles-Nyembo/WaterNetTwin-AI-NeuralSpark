"""Schémas Pydantic (validation des entrées)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from simulation.services.observations import SENSOR_BY_ID
from simulation.services.simulator import load_network

_PIPES = None


def _pipes():
    global _PIPES
    if _PIPES is None:
        _PIPES = set(load_network().pipe_name_list)
    return _PIPES


class ScenarioIn(BaseModel):
    name: str | None = Field(None, max_length=120)
    scenario_type: Literal["normal", "leak", "pump_failure", "valve_malfunction", "sensor_fault"] = "normal"
    seed: int | None = Field(None, ge=0, le=10**9)
    pipe_id: str | None = None
    leak_lps: float | None = Field(None, gt=0, le=30)
    start_h: float | None = Field(None, ge=0, le=23.5)
    asset_id: str | None = None
    mode: Literal["stuck_open", "stuck_closed", "bias", "stuck", "drift"] | None = None
    sensor_id: str | None = None
    magnitude: float | None = Field(None, ge=-50, le=50)

    @model_validator(mode="after")
    def check(self):
        t = self.scenario_type
        if t == "leak":
            if self.pipe_id not in _pipes():
                raise ValueError("pipe_id inconnu ou manquant")
            if self.leak_lps is None:
                raise ValueError("leak_lps requis pour une fuite")
            self.start_h = 6.0 if self.start_h is None else self.start_h
        elif t == "pump_failure":
            if self.asset_id not in ("PU1", "PU2"):
                raise ValueError("asset_id doit être PU1 ou PU2")
            self.start_h = 8.0 if self.start_h is None else self.start_h
        elif t == "valve_malfunction":
            if self.asset_id not in ("V-D1", "V-BC") or self.mode not in ("stuck_open", "stuck_closed"):
                raise ValueError("asset_id V-D1/V-BC et mode stuck_open/stuck_closed requis")
            self.start_h = 8.0 if self.start_h is None else self.start_h
        elif t == "sensor_fault":
            if self.sensor_id not in SENSOR_BY_ID or self.mode not in ("bias", "stuck", "drift"):
                raise ValueError("sensor_id valide et mode bias/stuck/drift requis")
            self.start_h = 8.0 if self.start_h is None else self.start_h
            self.magnitude = 3.0 if self.magnitude is None else self.magnitude
        return self


class RunRequest(BaseModel):
    scenario: ScenarioIn | None = None
    scenario_id: int | None = Field(None, description="Rejouer un scénario enregistré (modèle ou historique)")
    run_async: bool = True

    @model_validator(mode="after")
    def one(self):
        if (self.scenario is None) == (self.scenario_id is None):
            raise ValueError("fournir exactement un de 'scenario' ou 'scenario_id'")
        return self


class LocalizeRequest(BaseModel):
    run_id: int
    zone: Literal["A", "B", "C", "D"] | None = None


class DetectRequest(BaseModel):
    run_id: int


class SimulateInterventionRequest(BaseModel):
    pipe_id: str
    leak_lps: float = Field(4.0, gt=0, le=30)
    options: list[Literal["none", "pressure_reduction", "isolate", "repair", "renewal"]] | None = None
    repair_hours: float = Field(4.0, gt=0, le=48)

    @model_validator(mode="after")
    def check(self):
        if self.pipe_id not in _pipes():
            raise ValueError("pipe_id inconnu")
        return self


class InterventionIn(BaseModel):
    asset_id: str
    intervention_type: Literal["inspection", "repair", "isolate", "pressure_reduction", "renewal", "pump_repair",
                               "valve_repair", "sensor_recalibration"]
    title: str = Field(..., max_length=200)
    rationale: str | None = None
    anomaly_id: int | None = None
    priority: float | None = None
    operator: str = Field("opérateur", max_length=80)


class DecisionIn(BaseModel):
    decision: Literal["accept", "reject"]
    operator: str = Field("opérateur", max_length=80)
    comment: str | None = Field(None, max_length=2000)


class ExecuteIn(BaseModel):
    operator: str = Field("opérateur", max_length=80)
    comment: str | None = Field(None, max_length=2000)


class CommentIn(BaseModel):
    operator: str = Field("opérateur", max_length=80)
    comment: str = Field(..., min_length=1, max_length=2000)


class TwinEventIn(BaseModel):
    event_type: Literal["field_observation", "operator_note", "asset_status_change"]
    asset_id: str | None = None
    payload: dict = Field(default_factory=dict)
    operational_status: Literal["normal", "suspect", "failed", "isolated"] | None = None


class PriorityParams(BaseModel):
    w_risk: float = Field(1.0, ge=0, le=5)
    w_criticality: float = Field(1.0, ge=0, le=5)
    w_cost: float = Field(1.0, ge=0, le=5)
    crews: int = Field(3, ge=0, le=50)
