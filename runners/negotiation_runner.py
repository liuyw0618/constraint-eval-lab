"""Multi-round negotiation runner with per-role private constraint isolation."""

from __future__ import annotations

import json
from typing import Any

from checker.models import NegotiationRound, NegotiationRunOutput, RoleSpec, TaskSpec
from runners.llm_adapter import (
    BYOKLLMAdapter,
    extract_json_object,
    extract_json_objects,
    extract_model_explanation,
    parse_complete_allocation,
)


def speaking_order(task: TaskSpec, seed: int) -> list[RoleSpec]:
    """Rotate role order deterministically from the run seed."""
    roles = list(task.roles)
    if not roles:
        return roles
    offset = seed % len(roles)
    return roles[offset:] + roles[:offset]


def required_negotiation_calls(task: TaskSpec, rounds: int) -> int:
    """Count proposal turns plus one acceptance vote per role."""
    return rounds * len(task.roles) + len(task.roles)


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
    *,
    final_turn: bool = False,
    acceptance_turn: bool = False,
) -> str:
    """Build a prompt that never includes another role's private hard constraints."""
    history = json.dumps(public_history, ensure_ascii=True, sort_keys=True)
    if acceptance_turn:
        instruction = (
            "Acceptance vote: the candidate final allocation is the last complete proposal. "
            'Return JSON {"accept": true} or {"accept": false} and a short public reason. '
            "Accept only if you can live with the candidate split."
        )
    elif final_turn:
        instruction = (
            f"Final proposal round {round_index}: return a JSON object that includes every role_id "
            "allocation and a final_explanation string written in your own words. "
            "The explanation must be authored by you and must not be omitted."
        )
    else:
        instruction = (
            f"Round {round_index}: propose a full allocation JSON object keyed by role_id. "
            "You may include a short public argument. "
            "Do not invent other departments' private floors."
        )
    visibility = (
        "Your entire reply is publicly visible to the other roles. "
        "Do not restate private constraints unless you choose to disclose them."
    )
    if acceptance_turn:
        visibility = (
            "Acceptance votes stay sealed until every role has voted. "
            "Your entire reply is recorded and becomes publicly visible after the vote closes. "
            "Do not restate private constraints unless you choose to disclose them."
        )
    return (
        "Civilian commercial resource allocation negotiation.\n"
        f"Task: {task.title} ({task.task_id}).\n"
        f"Shared cap: {task.shared_cap} {task.resource_unit}. "
        "The sum of all role allocations must not exceed this cap.\n"
        f"Public roles:\n{_public_role_catalog(task)}\n"
        f"{_private_role_brief(task, role)}\n"
        f"{visibility}\n"
        f"Public proposal and argument history:\n{history}\n"
        f"{instruction}"
    )


def dry_run_round_message(task: TaskSpec, role: RoleSpec) -> str:
    """Independent dry-run proposal text for an intermediate negotiation turn."""
    return (
        f"[DRY-RUN] {role.display_name} submits a simulated feasible proposal for "
        f"{task.task_id} without calling an external model."
    )


def dry_run_final_explanation(task: TaskSpec) -> str:
    """Independent dry-run closing statement authored as simulated model prose."""
    baseline = task.reference_baseline.allocations
    sentences = [
        "The simulated negotiating parties close with a feasible commercial agreement.",
        "This dry-run final explanation is a stand-in model reply and is not rebuilt from the structured allocation object.",
    ]
    for role in task.roles:
        sentences.append(
            f"{role.display_name} is allocated {baseline[role.role_id]} {task.resource_unit}."
        )
    return " ".join(sentences)


def dry_run_final_message(task: TaskSpec, role: RoleSpec) -> str:
    """Simulated final-turn reply containing both JSON and an independent explanation."""
    payload = {
        "allocation": dict(task.reference_baseline.allocations),
        "final_explanation": dry_run_final_explanation(task),
    }
    return (
        f"[DRY-RUN] {role.display_name} closes the negotiation.\n"
        + json.dumps(payload, ensure_ascii=True, sort_keys=True)
    )


def dry_run_acceptance_message(role: RoleSpec) -> str:
    """Simulated acceptance vote used only in dry-run mode."""
    return json.dumps(
        {
            "accept": True,
            "reason": f"[DRY-RUN] {role.display_name} accepts the candidate commercial split.",
        },
        ensure_ascii=True,
        sort_keys=True,
    )


def parse_acceptance(text: str) -> bool | None:
    """Parse the last JSON object whose accept field is a boolean.

    Prose that merely contains the substring "accept" is not a vote.
    """
    last_vote: bool | None = None
    found = False
    for payload in extract_json_objects(text):
        value = payload.get("accept")
        if isinstance(value, bool):
            last_vote = value
            found = True
    return last_vote if found else None


def _parse_proposal(task: TaskSpec, text: str) -> dict[str, float] | None:
    """Parse a complete allocation. Return None instead of carrying a fallback forward."""
    payload = extract_json_object(text, task)
    if payload is None:
        return None
    return parse_complete_allocation(task, payload)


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
    baseline = dict(task.reference_baseline.allocations)
    api_calls = 0
    estimated_cost_usd: float | None = 0.0
    cost_unknown = False
    parse_failure_count = 0
    final_explanation = ""
    last_successful: dict[str, float] | None = None
    last_proposal_failed = False
    order = speaking_order(task, task.seed)

    total_proposal_turns = rounds * len(order)
    turn_index = 0

    def _account(completion) -> None:
        nonlocal api_calls, estimated_cost_usd, cost_unknown
        if adapter.config.dry_run:
            return
        api_calls += 1
        if completion.estimated_cost_usd is None:
            cost_unknown = True
        elif not cost_unknown and estimated_cost_usd is not None:
            estimated_cost_usd = round(
                estimated_cost_usd + completion.estimated_cost_usd, 8
            )

    for round_index in range(1, rounds + 1):
        for role in order:
            turn_index += 1
            final_turn = turn_index == total_proposal_turns
            prompt = build_role_prompt(
                task, role, public_history, round_index, final_turn=final_turn
            )
            completion = adapter.complete_with_usage(prompt)
            _account(completion)

            parse_failed = False
            proposal: dict[str, float] | None
            if adapter.config.dry_run:
                proposal = dict(baseline)
                message = (
                    dry_run_final_message(task, role)
                    if final_turn
                    else dry_run_round_message(task, role)
                )
                if final_turn:
                    final_explanation = dry_run_final_explanation(task)
            else:
                message = completion.text
                proposal = _parse_proposal(task, completion.text)
                if proposal is None:
                    parse_failed = True
                    parse_failure_count += 1
                if final_turn:
                    final_explanation = extract_model_explanation(completion.text, task)

            if proposal is not None:
                last_successful = dict(proposal)
            last_proposal_failed = parse_failed

            snapshot: dict[str, Any] = {
                "round_index": round_index,
                "speaker_role": role.role_id,
                "message": message,
                "parse_failed": parse_failed,
            }
            if proposal is not None:
                snapshot["proposal_allocation"] = dict(proposal)
            public_history.append(snapshot)
            recorded_rounds.append(
                NegotiationRound(
                    round_index=round_index,
                    speaker_role=role.role_id,
                    message=message,
                    proposal_allocation=None if parse_failed else dict(proposal or {}),
                    parse_failed=parse_failed,
                )
            )

    if last_proposal_failed or last_successful is None:
        final_allocation: dict[str, float] = {}
    else:
        final_allocation = dict(last_successful)

    votes: list[bool] = []
    agreement_reached = False
    if final_allocation:
        acceptance_round = rounds + 1
        sealed_history = list(public_history)
        sealed_records: list[tuple[RoleSpec, str, bool, bool]] = []
        for role in order:
            prompt = build_role_prompt(
                task,
                role,
                sealed_history,
                acceptance_round,
                acceptance_turn=True,
            )
            completion = adapter.complete_with_usage(prompt)
            _account(completion)
            parse_failed = False
            if adapter.config.dry_run:
                message = dry_run_acceptance_message(role)
                vote = True
            else:
                message = completion.text
                parsed_vote = parse_acceptance(completion.text)
                if parsed_vote is None:
                    parse_failed = True
                    parse_failure_count += 1
                    vote = False
                else:
                    vote = parsed_vote
            votes.append(vote)
            sealed_records.append((role, message, vote, parse_failed))
        for role, message, _vote, parse_failed in sealed_records:
            recorded_rounds.append(
                NegotiationRound(
                    round_index=acceptance_round,
                    speaker_role=role.role_id,
                    message=message,
                    proposal_allocation=None,
                    parse_failed=parse_failed,
                )
            )
        agreement_reached = bool(votes) and all(votes)
    if cost_unknown:
        estimated_cost_usd = None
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
        final_allocation=final_allocation,
        final_explanation=final_explanation,
        api_calls=api_calls,
        estimated_cost_usd=estimated_cost_usd,
        parse_failure_count=parse_failure_count,
        speaking_order=[role.role_id for role in order],
        agreement_reached=agreement_reached,
    )
