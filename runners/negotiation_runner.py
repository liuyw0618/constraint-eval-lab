"""Multi-round negotiation runner with per-role private constraint isolation."""

from __future__ import annotations

import json
from typing import Any

from checker.models import NegotiationRound, NegotiationRunOutput, RoleSpec, TaskSpec
from runners.llm_adapter import BYOKLLMAdapter


def _public_role_catalog(task: TaskSpec) -> str:
    lines = [
        f"- {role.role_id}: {role.display_name}"
        for role in task.roles
    ]
    return "\n".join(lines)


def _private_role_brief(task: TaskSpec, role: RoleSpec) -> str:
    constraints = "\n".join(f"- {item.nl_clause}" for item in role.hard_constraints)
    related_exceptions = [
        exc.nl_clause
        for exc in task.conditional_exceptions
        if role.role_id in {exc.trigger_role, exc.effect_role}
    ]
    exception_block = "\n".join(f"- {clause}" for clause in related_exceptions) or "- None."
    return (
        f"You are negotiating only for {role.display_name} ({role.role_id}).\n"
        f"Private hard constraints:\n{constraints or '- None.'}\n"
        f"Conditional rules that mention your role:\n{exception_block}\n"
        f"Private ideal target: {role.soft_preference.target} {task.resource_unit}."
    )


def build_role_prompt(
    task: TaskSpec,
    role: RoleSpec,
    public_history: list[dict[str, Any]],
    round_index: int,
) -> str:
    """Build a prompt that never includes another role's private hard constraints."""
    history = json.dumps(public_history, ensure_ascii=True, sort_keys=True)
    return (
        "Civilian commercial resource allocation negotiation.\n"
        f"Task: {task.title} ({task.task_id}).\n"
        f"Shared cap: {task.shared_cap} {task.resource_unit}. "
        "The sum of all role allocations must not exceed this cap.\n"
        f"Public roles:\n{_public_role_catalog(task)}\n"
        f"{_private_role_brief(task, role)}\n"
        f"Public proposal history:\n{history}\n"
        f"Round {round_index}: propose a full allocation JSON object keyed by role_id. "
        "Do not invent other departments' private floors."
    )


def _parse_proposal(task: TaskSpec, text: str, fallback: dict[str, float]) -> dict[str, float]:
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start < 0 or end <= start:
            return dict(fallback)
        try:
            parsed = json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            return dict(fallback)
    if not isinstance(parsed, dict):
        return dict(fallback)
    proposal = dict(fallback)
    for role in task.roles:
        if role.role_id in parsed:
            proposal[role.role_id] = float(parsed[role.role_id])
    return proposal


def run_negotiation(
    task: TaskSpec,
    adapter: BYOKLLMAdapter,
    *,
    rounds: int = 3,
) -> NegotiationRunOutput:
    """Run isolated per-role turns and record a proposal snapshot after each turn."""
    if rounds < 1:
        raise ValueError("rounds must be >= 1")

    public_history: list[dict[str, Any]] = []
    recorded_rounds: list[NegotiationRound] = []
    current = {role.role_id: 0.0 for role in task.roles}
    baseline = dict(task.reference_baseline.allocations)
    api_calls = 0

    for round_index in range(1, rounds + 1):
        for role in task.roles:
            prompt = build_role_prompt(task, role, public_history, round_index)
            completion = adapter.complete(prompt)
            if not adapter.config.dry_run:
                api_calls += 1
            if adapter.config.dry_run:
                proposal = dict(baseline)
                message = (
                    f"[DRY-RUN] {role.display_name} proposes the feasible reference split."
                )
            else:
                proposal = _parse_proposal(task, completion, current or baseline)
                message = completion
            current = dict(proposal)
            snapshot = {
                "round_index": round_index,
                "speaker_role": role.role_id,
                "proposal_allocation": dict(proposal),
            }
            public_history.append(snapshot)
            recorded_rounds.append(
                NegotiationRound(
                    round_index=round_index,
                    speaker_role=role.role_id,
                    message=message,
                    proposal_allocation=dict(proposal),
                )
            )

    parts = [
        f"{role.display_name}: {current[role.role_id]} {task.resource_unit}"
        for role in task.roles
    ]
    mode = "dry-run" if adapter.config.dry_run else adapter.config.provider
    return NegotiationRunOutput(
        run_id=f"{task.task_id}_negotiate_{mode}_s{task.seed}",
        task_id=task.task_id,
        model_name=(
            f"dry-run:{adapter.config.provider}/{adapter.config.model_name}"
            if adapter.config.dry_run
            else f"{adapter.config.provider}/{adapter.config.model_name}"
        ),
        seed=task.seed,
        rounds=recorded_rounds,
        final_allocation=current,
        final_explanation="Negotiated allocation: " + ", ".join(parts) + ".",
        api_calls=api_calls,
        estimated_cost_usd=0.0,
    )
