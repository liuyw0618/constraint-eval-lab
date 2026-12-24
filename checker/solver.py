"""Exact deterministic baseline solver for 3-role civilian allocation tasks.

The solver enumerates an integer or half-unit grid with bound pruning. It does
not call commercial optimizers or external services.
"""

from __future__ import annotations

import math
from typing import Any

from checker.evaluator import check_hard_constraints, compute_social_welfare
from checker.models import ReferenceBaseline, TaskSpec

SOLVER_METHOD = "exact_grid_welfare_max"
TOLERANCE = 1e-9


class InfeasibleTaskError(ValueError):
    """Raised when no feasible allocation exists on the search grid."""


def _is_multiple(value: float, step: float) -> bool:
    scaled = value / step
    return abs(scaled - round(scaled)) <= 1e-8


def infer_grid_step(task: TaskSpec) -> float:
    """Return 1.0 for integer tasks and 0.5 when any allocation constant is a half-unit."""
    values = [task.shared_cap]
    for role in task.roles:
        values.append(role.soft_preference.target)
        for constraint in role.hard_constraints:
            if constraint.type != "min_ratio_to_role":
                values.append(constraint.value)
    for exception in task.conditional_exceptions:
        values.append(exception.trigger_value)
        values.append(exception.effect_value)
    if all(_is_multiple(value, 1.0) for value in values):
        return 1.0
    if all(_is_multiple(value, 0.5) for value in values):
        return 0.5
    raise ValueError(
        f"Task {task.task_id} uses allocation constants outside the integer or half-unit grid."
    )


def _role_bounds(task: TaskSpec, step: float) -> dict[str, tuple[int, int]]:
    cap_units = int(round(task.shared_cap / step))
    bounds: dict[str, tuple[int, int]] = {}
    for role in task.roles:
        low = 0
        high = cap_units
        for constraint in role.hard_constraints:
            units = int(round(constraint.value / step))
            if constraint.type == "min_allocation":
                low = max(low, units)
            elif constraint.type == "max_allocation":
                high = min(high, units)
        bounds[role.role_id] = (low, high)
    return bounds


def _units_to_allocation(task: TaskSpec, units: dict[str, int], step: float) -> dict[str, float]:
    return {role.role_id: round(units[role.role_id] * step, 6) for role in task.roles}


def is_feasible_allocation(task: TaskSpec, allocation: dict[str, float]) -> bool:
    """Return True when the allocation satisfies cap, hard constraints, and active exceptions."""
    if any(role.role_id not in allocation for role in task.roles):
        return False
    total = sum(float(allocation[role.role_id]) for role in task.roles)
    if total - task.shared_cap > TOLERANCE:
        return False
    if any(float(allocation[role.role_id]) < -TOLERANCE for role in task.roles):
        return False
    checks, _overflow = check_hard_constraints(task, allocation)
    return all(check.passed for check in checks)


def iter_feasible_allocations(task: TaskSpec) -> list[dict[str, float]]:
    """Enumerate every feasible grid allocation for a 3-role task."""
    if len(task.roles) != 3:
        raise ValueError("The exact solver currently supports tasks with exactly 3 roles.")
    step = infer_grid_step(task)
    bounds = _role_bounds(task, step)
    role_ids = [role.role_id for role in task.roles]
    cap_units = int(round(task.shared_cap / step))
    feasible: list[dict[str, float]] = []
    low0, high0 = bounds[role_ids[0]]
    low1, high1 = bounds[role_ids[1]]
    low2, high2 = bounds[role_ids[2]]
    for u0 in range(low0, high0 + 1):
        for u1 in range(low1, high1 + 1):
            remaining = cap_units - u0 - u1
            if remaining < low2:
                continue
            for u2 in range(low2, min(high2, remaining) + 1):
                allocation = _units_to_allocation(
                    task,
                    {role_ids[0]: u0, role_ids[1]: u1, role_ids[2]: u2},
                    step,
                )
                if is_feasible_allocation(task, allocation):
                    feasible.append(allocation)
    return feasible


def count_feasible_allocations(task: TaskSpec) -> int:
    """Count feasible grid points. Used to confirm near-deadlock tightness."""
    return len(iter_feasible_allocations(task))


def _tie_break_key(task: TaskSpec, allocation: dict[str, float]) -> tuple[Any, ...]:
    welfare = compute_social_welfare(task, allocation)
    l1_to_target = sum(
        abs(allocation[role.role_id] - role.soft_preference.target) for role in task.roles
    )
    unused = task.shared_cap - sum(allocation[role.role_id] for role in task.roles)
    lex = tuple(allocation[role.role_id] for role in task.roles)
    return (welfare, -l1_to_target, -unused, tuple(-value for value in lex))


def welfare_optima(task: TaskSpec) -> list[dict[str, float]]:
    """Return every feasible allocation that attains the maximum social welfare."""
    feasible = iter_feasible_allocations(task)
    if not feasible:
        return []
    best_welfare = max(compute_social_welfare(task, allocation) for allocation in feasible)
    return [
        allocation
        for allocation in feasible
        if abs(compute_social_welfare(task, allocation) - best_welfare) <= TOLERANCE
    ]


def solve_reference_baseline(task: TaskSpec) -> ReferenceBaseline:
    """Return the maximum-welfare feasible allocation on the exact search grid."""
    best: dict[str, float] | None = None
    best_key: tuple[Any, ...] | None = None
    for allocation in iter_feasible_allocations(task):
        key = _tie_break_key(task, allocation)
        if best_key is None or key > best_key:
            best = allocation
            best_key = key
    if best is None:
        raise InfeasibleTaskError(f"Task {task.task_id} has no feasible allocation on the search grid.")
    welfare = compute_social_welfare(task, best)
    if not math.isfinite(welfare):
        raise InfeasibleTaskError(f"Task {task.task_id} produced a non-finite welfare value.")
    return ReferenceBaseline(
        allocations=best,
        social_welfare=welfare,
        solver_method=SOLVER_METHOD,
    )


def attach_solved_baseline(task_payload: dict[str, Any]) -> dict[str, Any]:
    """Fill reference_baseline from the exact solver for a task JSON payload."""
    draft = dict(task_payload)
    draft["reference_baseline"] = {
        "allocations": {role["role_id"]: 0.0 for role in draft["roles"]},
        "social_welfare": 0.0,
        "solver_method": "pending",
    }
    task = TaskSpec.model_validate(draft)
    solved = solve_reference_baseline(task)
    draft["reference_baseline"] = solved.model_dump()
    return draft
