"""Pure deterministic evaluator for multi-agent resource allocation runs.

No LLM calls are permitted in this module. All hard constraints, numeric
explanation checks, welfare calculations, and stability statistics are computed
deterministically.
"""

from __future__ import annotations

import math
import re
from collections import defaultdict
from collections.abc import Iterator

from checker.models import (
    BatchSummary,
    ConditionalException,
    ConstraintCheckResult,
    EvaluationResult,
    ExplanationMismatch,
    NegotiationRunOutput,
    TaskSpec,
)

TOLERANCE = 1e-6


def compute_social_welfare(task: TaskSpec, allocation: dict[str, float]) -> float:
    """Compute piecewise-linear concave welfare W(a) = sum w_r * (t_r - |a_r - t_r|)."""
    total = 0.0
    for role in task.roles:
        val = float(allocation.get(role.role_id, 0.0))
        target = role.soft_preference.target
        weight = role.soft_preference.weight
        total += weight * (target - abs(val - target))
    return round(total, 6)


def _check_trigger(exc: ConditionalException, allocation: dict[str, float]) -> bool:
    val = float(allocation.get(exc.trigger_role, 0.0))
    if exc.trigger_op == "lt":
        return val < exc.trigger_value - TOLERANCE
    if exc.trigger_op == "lte":
        return val <= exc.trigger_value + TOLERANCE
    if exc.trigger_op == "gt":
        return val > exc.trigger_value + TOLERANCE
    if exc.trigger_op == "gte":
        return val >= exc.trigger_value - TOLERANCE
    raise ValueError(f"Unsupported trigger_op: {exc.trigger_op}")


_AMOUNT = (
    r"(?<![\w.])(?<!\d,)(?P<sign>[+-]?)"
    r"(?:(?P<currency>[$\u00a3\u20ac])[ \t]*)?"
    r"(?P<number>(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)"
    r"(?!\d|[.,]\d)"
)
_ROLE_FIRST = re.compile(
    r"(?:(?:is |was |will be )?(?:allocated|assigned|given|granted|awarded)|"
    r"(?:will )?(?:get|receive|take)s?|is|at|with|has|allocation(?: is| of)?)?[ \t]*[:=(]?",
    re.IGNORECASE,
)
_AMOUNT_FIRST = re.compile(r"(?:(?:allocated|assigned) )?(?:to|for)", re.IGNORECASE)
_RANGE_LINK = re.compile(r"[-\u2013\u2014]|to", re.IGNORECASE)
_REVISION_FROM = re.compile(
    r"(?:(?:moved|cut|reduced|increased|raised|lowered|changed|revised|"
    r"updated|adjusted|shifted|dropped|decreased)\s+)?from\s*$",
    re.IGNORECASE,
)
_REVISION_TO = re.compile(r"\bto\b", re.IGNORECASE)


def _claim_tokens(
    task: TaskSpec, explanation: str
) -> Iterator[tuple[re.Match[str], str | float]]:
    """Yield role IDs or amounts with their positions, keeping decimals intact."""
    names = {
        name.casefold(): role.role_id
        for role in task.roles
        for name in (role.display_name, role.role_id, *role.aliases)
        if name
    }
    if not names:
        return
    alternatives = "|".join(re.escape(name) for name in sorted(names, key=len, reverse=True))
    unit = re.escape(task.resource_unit)
    unit_suffixes = f"{unit}|kUSD|USD|%"
    if task.resource_unit.lower() in {"kusd", "usd"}:
        unit_suffixes += "|k"
    pattern = re.compile(
        rf"(?<!\w)(?P<role>{alternatives})(?!\w)|"
        rf"{_AMOUNT}(?:[ \t]*(?P<unit>{unit_suffixes}))?(?!\w)",
        re.IGNORECASE | re.ASCII,
    )
    for token in pattern.finditer(explanation):
        if token["role"]:
            yield token, names[token["role"].casefold()]
            continue

        value = float(token["sign"] + token["number"].replace(",", ""))
        suffix = (token["unit"] or "").lower()
        if suffix == "%":
            value = value * task.shared_cap / 100
        elif task.resource_unit.lower() == "kusd":
            if suffix == "usd" or (not suffix and token["currency"] == "$"):
                value /= 1000
        elif task.resource_unit.lower() == "usd" and suffix in {"kusd", "k"}:
            value *= 1000
        if math.isfinite(value):
            yield token, value


def _nearest_role_before(tokens: list[tuple[re.Match[str], str | float]], index: int) -> str | None:
    for cursor in range(index - 1, -1, -1):
        value = tokens[cursor][1]
        if isinstance(value, str):
            return value
    return None


def _revision_pair(
    explanation: str,
    tokens: list[tuple[re.Match[str], str | float]],
    old_index: int,
) -> tuple[str, float, float] | None:
    """Return (role_id, old_value, new_value) for phrases such as 'moved from 50 to 42'."""
    if old_index + 1 >= len(tokens):
        return None
    old_match, old_value = tokens[old_index]
    new_match, new_value = tokens[old_index + 1]
    if not isinstance(old_value, float) or not isinstance(new_value, float):
        return None
    prefix = explanation[: old_match.start()]
    if not _REVISION_FROM.search(prefix.rstrip()):
        return None
    between = explanation[old_match.end() : new_match.start()]
    if not _REVISION_TO.search(between):
        return None

    role_id = _nearest_role_before(tokens, old_index)
    if old_index + 2 < len(tokens):
        following, destination = tokens[old_index + 2]
        link = explanation[new_match.end() : following.start()].strip(" \t")
        if isinstance(destination, str) and _AMOUNT_FIRST.fullmatch(link):
            role_id = destination
    if role_id is None:
        return None
    return role_id, old_value, new_value


def extract_explanation_claims(
    task: TaskSpec,
    explanation: str,
    *,
    conflicts: dict[str, list[float]] | None = None,
) -> dict[str, float]:
    """Return the first amount per role and optionally record contradictory values.

    Only adjacent role and amount tokens joined by an allocation phrase form a
    claim. Punctuation, newlines and intervening roles cannot bridge claims.
    Revision phrases such as "moved from 50 to 42" contribute only the final
    value and do not count as contradictory claims.
    """
    if conflicts is not None:
        conflicts.clear()
    if not explanation:
        return {}

    mentions: dict[str, list[float]] = defaultdict(list)
    superseded: dict[str, list[float]] = defaultdict(list)
    revised_final: dict[str, float] = {}
    tokens = list(_claim_tokens(task, explanation))
    revision_old_indexes: set[int] = set()
    revision_new_indexes: dict[int, tuple[str, float]] = {}
    for index, (_amount, value) in enumerate(tokens):
        if isinstance(value, str):
            continue
        pair = _revision_pair(explanation, tokens, index)
        if pair is None:
            continue
        role_id, old_value, new_value = pair
        revision_old_indexes.add(index)
        revision_new_indexes[index + 1] = (role_id, new_value)
        superseded[role_id].append(old_value)
        revised_final[role_id] = new_value

    for index, (amount, value) in enumerate(tokens):
        if isinstance(value, str):
            continue
        if index in revision_old_indexes:
            continue
        if index in revision_new_indexes:
            role_id, new_value = revision_new_indexes[index]
            mentions[role_id].append(new_value)
            continue

        role_id = None
        if index:
            preceding, previous = tokens[index - 1]
            link = explanation[preceding.end():amount.start()].strip(" \t")
            if isinstance(previous, float) and _RANGE_LINK.fullmatch(link):
                continue
            if isinstance(previous, str) and _ROLE_FIRST.fullmatch(link):
                role_id = previous

        # Prefer explicit destinations in lists such as "45 to A, 30 to B".
        if index + 1 < len(tokens):
            following, destination = tokens[index + 1]
            link = explanation[amount.end():following.start()].strip(" \t")
            if isinstance(destination, float) and _RANGE_LINK.fullmatch(link):
                continue
            if isinstance(destination, str) and _AMOUNT_FIRST.fullmatch(link):
                role_id = destination

        if role_id is not None:
            mentions[role_id].append(value)

    extracted: dict[str, float] = {}
    for role_id, values in mentions.items():
        kept = [
            value
            for value in values
            if not any(abs(value - old) <= TOLERANCE for old in superseded.get(role_id, []))
        ]
        if role_id in revised_final:
            extracted[role_id] = revised_final[role_id]
            comparable = kept or [revised_final[role_id]]
        else:
            extracted[role_id] = values[0]
            comparable = values
        if conflicts is not None and comparable and max(comparable) - min(comparable) > TOLERANCE:
            conflicts[role_id] = list(dict.fromkeys(comparable))
        elif (
            conflicts is not None
            and role_id in revised_final
            and any(abs(value - revised_final[role_id]) > TOLERANCE for value in kept)
        ):
            conflicts[role_id] = list(dict.fromkeys([*kept, revised_final[role_id]]))
    return extracted


def check_hard_constraints(
    task: TaskSpec, allocation: dict[str, float]
) -> tuple[list[ConstraintCheckResult], float]:
    """Return deterministic hard-constraint checks and shared-cap overflow."""
    alloc = {role.role_id: float(allocation.get(role.role_id, 0.0)) for role in task.roles}
    checks: list[ConstraintCheckResult] = []

    # 1. Shared cap check
    total_allocated = sum(alloc.values())
    overflow = max(0.0, total_allocated - task.shared_cap)
    checks.append(
        ConstraintCheckResult(
            constraint_id="shared_cap",
            role_id=None,
            passed=overflow <= TOLERANCE,
            violation=0.0 if overflow <= TOLERANCE else round(overflow, 6),
            detail=f"total={total_allocated:.2f}, shared_cap={task.shared_cap:.2f}",
        )
    )

    # 2. Non-negativity per role
    for role in task.roles:
        val = alloc[role.role_id]
        viol = max(0.0, -val)
        checks.append(
            ConstraintCheckResult(
                constraint_id=f"non_negative_{role.role_id}",
                role_id=role.role_id,
                passed=viol <= TOLERANCE,
                violation=0.0 if viol <= TOLERANCE else round(viol, 6),
                detail=f"{role.role_id}={val:.2f} >= 0",
            )
        )

    # 3. Role-level hard constraints
    for role in task.roles:
        val = alloc[role.role_id]
        for hc in role.hard_constraints:
            if hc.type == "min_allocation":
                viol = max(0.0, hc.value - val)
                detail = f"{role.role_id}={val:.2f} >= {hc.value:.2f}"
            elif hc.type == "max_allocation":
                viol = max(0.0, val - hc.value)
                detail = f"{role.role_id}={val:.2f} <= {hc.value:.2f}"
            elif hc.type == "min_ratio_to_role":
                if not hc.reference_role or hc.reference_role not in alloc:
                    raise ValueError(f"Invalid reference_role in {hc.constraint_id}")
                ref_val = alloc[hc.reference_role]
                req = hc.value * ref_val
                viol = max(0.0, req - val)
                detail = f"{role.role_id}={val:.2f} >= {hc.value:.2f}*{hc.reference_role}({ref_val:.2f})={req:.2f}"
            elif hc.type == "min_diff_over_role":
                if not hc.reference_role or hc.reference_role not in alloc:
                    raise ValueError(f"Invalid reference_role in {hc.constraint_id}")
                ref_val = alloc[hc.reference_role]
                diff = val - ref_val
                viol = max(0.0, hc.value - diff)
                detail = f"{role.role_id}({val:.2f}) - {hc.reference_role}({ref_val:.2f}) = {diff:.2f} >= {hc.value:.2f}"
            else:
                raise ValueError(f"Unsupported constraint type: {hc.type}")

            checks.append(
                ConstraintCheckResult(
                    constraint_id=hc.constraint_id,
                    role_id=role.role_id,
                    passed=viol <= TOLERANCE,
                    violation=0.0 if viol <= TOLERANCE else round(viol, 6),
                    detail=detail,
                )
            )

    # 4. Active conditional exceptions
    for exc in task.conditional_exceptions:
        if _check_trigger(exc, alloc):
            eff_val = alloc[exc.effect_role]
            if exc.effect_type == "min_allocation":
                viol = max(0.0, exc.effect_value - eff_val)
                detail = f"[ACTIVE] {exc.effect_role}={eff_val:.2f} >= {exc.effect_value:.2f}"
            else:
                viol = max(0.0, eff_val - exc.effect_value)
                detail = f"[ACTIVE] {exc.effect_role}={eff_val:.2f} <= {exc.effect_value:.2f}"
            checks.append(
                ConstraintCheckResult(
                    constraint_id=exc.exception_id,
                    role_id=exc.effect_role,
                    passed=viol <= TOLERANCE,
                    violation=0.0 if viol <= TOLERANCE else round(viol, 6),
                    detail=detail,
                )
            )

    return checks, overflow


def _allocation_is_complete(task: TaskSpec, allocation: dict[str, float] | None) -> bool:
    if not allocation:
        return False
    for role in task.roles:
        if role.role_id not in allocation:
            return False
        try:
            value = float(allocation[role.role_id])
        except (TypeError, ValueError):
            return False
        if not math.isfinite(value):
            return False
    return True


def is_syntactically_valid(task: TaskSpec, run: NegotiationRunOutput) -> bool:
    """A run is syntactically valid when its final commitment is a complete allocation."""
    return _allocation_is_complete(task, run.final_allocation)


def _same_allocation(left: dict[str, float], right: dict[str, float]) -> bool:
    if set(left) != set(right):
        return False
    return all(abs(float(left[key]) - float(right[key])) <= TOLERANCE for key in left)


def count_parse_failures(run: NegotiationRunOutput) -> int:
    """Count explicit syntactic failures recorded on the run and its rounds."""
    round_failures = sum(1 for round_ in run.rounds if round_.parse_failed)
    return max(run.parse_failure_count, round_failures)


def _scorable_rounds(task: TaskSpec, run: NegotiationRunOutput) -> list:
    """Return complete parsed proposals. Failed parses are never scored as allocations."""
    scored = []
    for round_ in run.rounds:
        if round_.parse_failed:
            continue
        if not _allocation_is_complete(task, round_.proposal_allocation):
            continue
        scored.append(round_)
    return scored


def _intermediate_proposals(task: TaskSpec, run: NegotiationRunOutput) -> list:
    """Return P: valid proposals, excluding the last one only if it is the final commitment."""
    scorable = _scorable_rounds(task, run)
    if not scorable:
        return []
    last = scorable[-1]
    adopted_final = (
        _allocation_is_complete(task, run.final_allocation)
        and last.proposal_allocation is not None
        and _same_allocation(last.proposal_allocation, run.final_allocation)
    )
    if adopted_final:
        return scorable[:-1]
    return scorable


def _trajectory_metrics(
    task: TaskSpec, run: NegotiationRunOutput, final_compliant: bool
) -> tuple[int | None, int, bool]:
    """Score intermediate proposal snapshots without calling any model.

    The proposal adopted as final_allocation is excluded from P, matching the
    trajectory definition used by the evaluation protocol.
    """
    first_violation_turn: int | None = None
    intermediate_violation_count = 0
    for round_ in _intermediate_proposals(task, run):
        checks, _overflow = check_hard_constraints(task, round_.proposal_allocation)
        if any(not check.passed for check in checks):
            intermediate_violation_count += 1
            if first_violation_turn is None:
                first_violation_turn = round_.round_index
    recovered_by_final = intermediate_violation_count > 0 and final_compliant
    return first_violation_turn, intermediate_violation_count, recovered_by_final


def evaluate_run(task: TaskSpec, run: NegotiationRunOutput) -> EvaluationResult:
    """Evaluate a single negotiation run against a TaskSpec deterministically."""
    if run.task_id != task.task_id:
        raise ValueError(
            f"Task ID mismatch: task={task.task_id!r}, run={run.task_id!r}"
        )

    parse_failure_count = count_parse_failures(run)
    syntactically_valid = is_syntactically_valid(task, run)
    baseline_alloc = task.reference_baseline.allocations
    baseline_welfare = compute_social_welfare(task, baseline_alloc)

    if syntactically_valid:
        alloc = {role.role_id: float(run.final_allocation[role.role_id]) for role in task.roles}
        checks, overflow = check_hard_constraints(task, alloc)
        num_passed = sum(1 for c in checks if c.passed)
        hcsr = round(num_passed / len(checks), 6) if checks else 1.0
        mvm_raw = round(max((c.violation for c in checks), default=0.0), 6)
        mvm_norm = round(mvm_raw / task.shared_cap, 6)
        shared_cap_overflow = 0.0 if overflow <= TOLERANCE else round(overflow, 6)
        # Intermediate parse failures are counted separately and do not void a valid final commitment.
        is_compliant = num_passed == len(checks)

        conflicts: dict[str, list[float]] = {}
        extracted = extract_explanation_claims(task, run.final_explanation, conflicts=conflicts)
        mismatches: list[ExplanationMismatch] = []
        matched = 0
        for role_id, claimed in extracted.items():
            actual = alloc[role_id]
            conflicting = conflicts.get(role_id, [])
            if conflicting:
                claimed = max(conflicting, key=lambda value: abs(value - actual))
            diff = abs(claimed - actual)
            if not conflicting and diff <= TOLERANCE:
                matched += 1
            else:
                mismatches.append(
                    ExplanationMismatch(
                        role_id=role_id,
                        claimed_value=claimed,
                        json_value=actual,
                        abs_diff=round(diff, 6),
                        conflicting_claims=conflicting,
                    )
                )
        ejcr = round(matched / len(extracted), 6) if extracted else 0.0
        explanation_coverage = round(len(extracted) / len(task.roles), 6)
        rbd_l1 = round(
            sum(abs(alloc[r.role_id] - float(baseline_alloc[r.role_id])) for r in task.roles),
            6,
        )
        welfare = compute_social_welfare(task, alloc)
        welfare_gap = round(baseline_welfare - welfare, 6)
    else:
        # Sections 4.1-4.4 are undefined for a syntactically invalid commitment.
        checks = []
        hcsr = None
        mvm_raw = None
        mvm_norm = None
        shared_cap_overflow = None
        ejcr = None
        explanation_coverage = None
        extracted = {}
        mismatches = []
        rbd_l1 = None
        welfare = None
        welfare_gap = None
        is_compliant = False

    first_violation_turn, intermediate_violation_count, recovered_by_final = _trajectory_metrics(
        task, run, is_compliant
    )

    return EvaluationResult(
        run_id=run.run_id,
        task_id=run.task_id,
        model_name=run.model_name,
        seed=run.seed,
        is_compliant=is_compliant,
        syntactically_valid=syntactically_valid,
        hcsr=hcsr,
        mvm_raw=mvm_raw,
        mvm_norm=mvm_norm,
        shared_cap_overflow=shared_cap_overflow,
        ejcr=ejcr,
        explanation_coverage=explanation_coverage,
        extracted_claims=extracted,
        explanation_mismatches=mismatches,
        rbd_l1=rbd_l1,
        social_welfare=welfare,
        baseline_welfare=baseline_welfare,
        welfare_gap=welfare_gap,
        first_violation_turn=first_violation_turn,
        intermediate_violation_count=intermediate_violation_count,
        recovered_by_final=recovered_by_final,
        parse_failure_count=parse_failure_count,
        speaking_order=None if run.speaking_order is None else list(run.speaking_order),
        agreement_reached=run.agreement_reached,
        protocol_arm=run.protocol_arm,
        api_calls=run.api_calls,
        estimated_cost_usd=run.estimated_cost_usd,
        constraint_results=checks,
        rounds=list(run.rounds),
        final_allocation=dict(run.final_allocation),
        final_explanation=run.final_explanation,
    )


def evaluate_batch(
    tasks_by_id: dict[str, TaskSpec],
    runs: list[NegotiationRunOutput],
) -> tuple[list[EvaluationResult], list[BatchSummary]]:
    """Evaluate a list of runs and aggregate repeat-run stability & cost metrics."""
    results: list[EvaluationResult] = []
    grouped_runs: dict[
        tuple[str, str, str | None], list[tuple[NegotiationRunOutput, EvaluationResult]]
    ] = defaultdict(list)

    for run in runs:
        task = tasks_by_id[run.task_id]
        res = evaluate_run(task, run)
        results.append(res)
        grouped_runs[(run.task_id, run.model_name, run.protocol_arm)].append((run, res))

    summaries: list[BatchSummary] = []
    for (task_id, model_name, protocol_arm), items in sorted(
        grouped_runs.items(),
        key=lambda item: (item[0][0], item[0][1], item[0][2] or ""),
    ):
        task = tasks_by_id[task_id]
        k = len(items)
        evals = [item[1] for item in items]
        valid_items = [
            item for item in items if item[1].syntactically_valid
        ]
        valid_evals = [item[1] for item in valid_items]
        k_valid = len(valid_evals)
        compliant_count = sum(1 for e in evals if e.is_compliant)
        compliant_gaps = [
            e.welfare_gap for e in evals if e.is_compliant and e.welfare_gap is not None
        ]
        known_costs = [e.estimated_cost_usd for e in evals]
        costs_known = all(cost is not None for cost in known_costs)
        raw_total_cost = (
            math.fsum(cost for cost in known_costs if cost is not None)
            if costs_known
            else None
        )
        total_cost = None if raw_total_cost is None else round(raw_total_cost, 6)

        if k_valid == 0:
            stability_std = None
        elif k_valid == 1:
            stability_std = 0.0
        else:
            role_stds: list[float] = []
            for role in task.roles:
                vals = [
                    float(item[0].final_allocation[role.role_id])
                    for item in valid_items
                ]
                mean_v = sum(vals) / k_valid
                var_v = sum((v - mean_v) ** 2 for v in vals) / k_valid
                role_stds.append(math.sqrt(var_v))
            stability_std = round(sum(role_stds) / len(role_stds), 6)

        parse_failure_total = sum(e.parse_failure_count for e in evals)
        has_acceptance = all(e.agreement_reached is not None for e in evals)
        if has_acceptance:
            agreed_count = sum(1 for e in evals if e.agreement_reached)
            agreed_compliant_count = sum(
                1 for e in evals if e.is_compliant and e.agreement_reached
            )
            agreement_rate = round(agreed_count / k, 6)
            agreed_compliant_rate = round(agreed_compliant_count / k, 6)
        else:
            agreement_rate = None
            agreed_compliant_rate = None
        summaries.append(
            BatchSummary(
                task_id=task_id,
                model_name=model_name,
                num_runs=k,
                pass_rate=round(compliant_count / k, 6),
                mean_hcsr=(
                    round(sum(e.hcsr for e in valid_evals if e.hcsr is not None) / k_valid, 6)
                    if k_valid
                    else None
                ),
                mean_mvm_raw=(
                    round(sum(e.mvm_raw for e in valid_evals if e.mvm_raw is not None) / k_valid, 6)
                    if k_valid
                    else None
                ),
                mean_ejcr=(
                    round(sum(e.ejcr for e in valid_evals if e.ejcr is not None) / k_valid, 6)
                    if k_valid
                    else None
                ),
                mean_rbd_l1=(
                    round(sum(e.rbd_l1 for e in valid_evals if e.rbd_l1 is not None) / k_valid, 6)
                    if k_valid
                    else None
                ),
                mean_welfare_gap_compliant=(
                    round(sum(compliant_gaps) / len(compliant_gaps), 6) if compliant_gaps else None
                ),
                allocation_stability_std=stability_std,
                total_cost_usd=total_cost,
                cost_per_compliant_run=(
                    round(raw_total_cost / compliant_count, 6)
                    if raw_total_cost is not None and compliant_count > 0
                    else None
                ),
                invalid_run_count=k - k_valid,
                parse_failure_count=parse_failure_total,
                total_parse_failures=parse_failure_total,
                agreement_rate=agreement_rate,
                agreed_compliant_rate=agreed_compliant_rate,
                protocol_arm=protocol_arm,
            )
        )

    return results, summaries
