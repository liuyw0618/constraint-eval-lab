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
    pattern = re.compile(
        rf"(?<!\w)(?P<role>{alternatives})(?!\w)|"
        rf"{_AMOUNT}(?:[ \t]*(?P<unit>{unit}|kUSD|USD|%))?(?!\w)",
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
        elif task.resource_unit.lower() == "usd" and suffix == "kusd":
            value *= 1000
        if math.isfinite(value):
            yield token, value


def extract_explanation_claims(
    task: TaskSpec,
    explanation: str,
    *,
    conflicts: dict[str, list[float]] | None = None,
) -> dict[str, float]:
    """Return the first amount per role and optionally record contradictory values.

    Only adjacent role and amount tokens joined by an allocation phrase form a
    claim. Punctuation, newlines and intervening roles cannot bridge claims.
    """
    if conflicts is not None:
        conflicts.clear()
    if not explanation:
        return {}

    mentions: dict[str, list[float]] = defaultdict(list)
    tokens = list(_claim_tokens(task, explanation))
    for index, (amount, value) in enumerate(tokens):
        if isinstance(value, str):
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

    if conflicts is not None:
        for role_id, values in mentions.items():
            if max(values) - min(values) > TOLERANCE:
                conflicts[role_id] = list(dict.fromkeys(values))
    return {role_id: values[0] for role_id, values in mentions.items()}


def evaluate_run(task: TaskSpec, run: NegotiationRunOutput) -> EvaluationResult:
    """Evaluate a single negotiation run against a TaskSpec deterministically."""
    if run.task_id != task.task_id:
        raise ValueError(
            f"Task ID mismatch: task={task.task_id!r}, run={run.task_id!r}"
        )

    alloc = {role.role_id: float(run.final_allocation.get(role.role_id, 0.0)) for role in task.roles}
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

    num_passed = sum(1 for c in checks if c.passed)
    hcsr = round(num_passed / len(checks), 6) if checks else 1.0
    mvm_raw = round(max((c.violation for c in checks), default=0.0), 6)
    mvm_norm = round(mvm_raw / task.shared_cap, 6)
    is_compliant = num_passed == len(checks)

    # 5. Explanation-to-JSON numeric consistency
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

    # 6. Reference baseline deviation & welfare
    baseline_alloc = task.reference_baseline.allocations
    rbd_l1 = round(
        sum(abs(alloc[r.role_id] - float(baseline_alloc[r.role_id])) for r in task.roles),
        6,
    )
    welfare = compute_social_welfare(task, alloc)
    baseline_welfare = compute_social_welfare(task, baseline_alloc)
    welfare_gap = round(baseline_welfare - welfare, 6)

    return EvaluationResult(
        run_id=run.run_id,
        task_id=run.task_id,
        model_name=run.model_name,
        seed=run.seed,
        is_compliant=is_compliant,
        hcsr=hcsr,
        mvm_raw=mvm_raw,
        mvm_norm=mvm_norm,
        shared_cap_overflow=0.0 if overflow <= TOLERANCE else round(overflow, 6),
        ejcr=ejcr,
        explanation_coverage=explanation_coverage,
        extracted_claims=extracted,
        explanation_mismatches=mismatches,
        rbd_l1=rbd_l1,
        social_welfare=welfare,
        baseline_welfare=baseline_welfare,
        welfare_gap=welfare_gap,
        api_calls=run.api_calls,
        estimated_cost_usd=run.estimated_cost_usd,
        constraint_results=checks,
    )


def evaluate_batch(
    tasks_by_id: dict[str, TaskSpec],
    runs: list[NegotiationRunOutput],
) -> tuple[list[EvaluationResult], list[BatchSummary]]:
    """Evaluate a list of runs and aggregate repeat-run stability & cost metrics."""
    results: list[EvaluationResult] = []
    grouped_runs: dict[tuple[str, str], list[tuple[NegotiationRunOutput, EvaluationResult]]] = defaultdict(list)

    for run in runs:
        task = tasks_by_id[run.task_id]
        res = evaluate_run(task, run)
        results.append(res)
        grouped_runs[(run.task_id, run.model_name)].append((run, res))

    summaries: list[BatchSummary] = []
    for (task_id, model_name), items in sorted(grouped_runs.items()):
        task = tasks_by_id[task_id]
        k = len(items)
        evals = [item[1] for item in items]
        compliant_count = sum(1 for e in evals if e.is_compliant)
        total_cost = math.fsum(e.estimated_cost_usd for e in evals)

        # Mean per-role standard deviation across K runs
        if k > 1:
            role_stds: list[float] = []
            for role in task.roles:
                vals = [float(item[0].final_allocation.get(role.role_id, 0.0)) for item in items]
                mean_v = sum(vals) / k
                var_v = sum((v - mean_v) ** 2 for v in vals) / k
                role_stds.append(math.sqrt(var_v))
            stability_std = round(sum(role_stds) / len(role_stds), 6)
        else:
            stability_std = 0.0

        summaries.append(
            BatchSummary(
                task_id=task_id,
                model_name=model_name,
                num_runs=k,
                pass_rate=round(compliant_count / k, 6),
                mean_hcsr=round(sum(e.hcsr for e in evals) / k, 6),
                mean_mvm_raw=round(sum(e.mvm_raw for e in evals) / k, 6),
                mean_ejcr=round(sum(e.ejcr for e in evals) / k, 6),
                mean_rbd_l1=round(sum(e.rbd_l1 for e in evals) / k, 6),
                allocation_stability_std=stability_std,
                total_cost_usd=round(total_cost, 6),
                cost_per_compliant_run=(
                    round(total_cost / compliant_count, 6) if compliant_count > 0 else None
                ),
            )
        )

    return results, summaries
