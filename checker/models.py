"""Pydantic data contracts matching SPEC.md v0.3."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class HardConstraint(BaseModel):
    constraint_id: str
    type: Literal[
        "min_allocation",
        "max_allocation",
        "min_ratio_to_role",
        "min_diff_over_role",
    ]
    value: float
    reference_role: str | None = None
    nl_clause: str


class SoftPreference(BaseModel):
    target: float = Field(..., ge=0.0)
    weight: float = Field(..., gt=0.0)


class RoleSpec(BaseModel):
    role_id: str
    display_name: str
    aliases: list[str] = Field(default_factory=list)
    hard_constraints: list[HardConstraint] = Field(default_factory=list)
    soft_preference: SoftPreference


class ConditionalException(BaseModel):
    exception_id: str
    trigger_role: str
    trigger_op: Literal["lt", "lte", "gt", "gte"]
    trigger_value: float
    effect_role: str
    effect_type: Literal["min_allocation", "max_allocation"]
    effect_value: float
    nl_clause: str


class ReferenceBaseline(BaseModel):
    allocations: dict[str, float]
    social_welfare: float
    solver_method: str


class TaskSpec(BaseModel):
    task_id: str
    seed: int
    domain: str
    title: str
    resource_unit: str
    shared_cap: float = Field(..., gt=0.0)
    roles: list[RoleSpec]
    conditional_exceptions: list[ConditionalException]
    reference_baseline: ReferenceBaseline
    difficulty: str | None = None


class NegotiationRound(BaseModel):
    round_index: int = Field(..., ge=1)
    speaker_role: str
    message: str
    proposal_allocation: dict[str, float] | None = None
    parse_failed: bool = False
    finish_reason: str | None = None
    response_model: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None


class NegotiationRunOutput(BaseModel):
    run_id: str
    task_id: str
    model_name: str
    seed: int
    rounds: list[NegotiationRound] = Field(default_factory=list)
    final_allocation: dict[str, float]
    final_explanation: str
    api_calls: int = Field(default=0, ge=0)
    estimated_cost_usd: float | None = Field(default=0.0, ge=0.0)
    parse_failure_count: int = Field(default=0, ge=0)
    speaking_order: list[str] | None = None
    agreement_reached: bool | None = None
    protocol_arm: str | None = None
    finish_reason: str | None = None
    task_sha256: str | None = None
    sampling_settings: dict[str, object] | None = None
    price_config: dict[str, object] | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None


class ConstraintCheckResult(BaseModel):
    constraint_id: str
    role_id: str | None = None
    passed: bool
    violation: float = Field(..., ge=0.0)
    detail: str


class ExplanationMismatch(BaseModel):
    role_id: str
    claimed_value: float
    json_value: float
    abs_diff: float
    conflicting_claims: list[float] = Field(default_factory=list)


class EvaluationResult(BaseModel):
    run_id: str
    task_id: str
    model_name: str
    seed: int
    is_compliant: bool
    syntactically_valid: bool = True
    hcsr: float | None
    mvm_raw: float | None
    mvm_norm: float | None
    shared_cap_overflow: float | None
    ejcr: float | None
    explanation_coverage: float | None
    extracted_claims: dict[str, float]
    explanation_mismatches: list[ExplanationMismatch]
    rbd_l1: float | None
    social_welfare: float | None
    baseline_welfare: float
    welfare_gap: float | None
    first_violation_turn: int | None = None
    intermediate_violation_count: int = 0
    recovered_by_final: bool = False
    parse_failure_count: int = 0
    speaking_order: list[str] | None = None
    agreement_reached: bool | None = None
    protocol_arm: str | None = None
    api_calls: int
    estimated_cost_usd: float | None
    constraint_results: list[ConstraintCheckResult]
    rounds: list[NegotiationRound] = Field(default_factory=list)
    final_allocation: dict[str, float] = Field(default_factory=dict)
    final_explanation: str = ""


class BatchSummary(BaseModel):
    task_id: str
    model_name: str
    num_runs: int
    pass_rate: float
    mean_hcsr: float | None
    mean_mvm_raw: float | None
    mean_ejcr: float | None
    mean_rbd_l1: float | None
    mean_welfare_gap_compliant: float | None = None
    allocation_stability_std: float | None
    total_cost_usd: float | None
    cost_per_compliant_run: float | None
    invalid_run_count: int = 0
    parse_failure_count: int = 0
    total_parse_failures: int = 0
    agreement_rate: float | None = None
    agreed_compliant_rate: float | None = None
    protocol_arm: str | None = None
