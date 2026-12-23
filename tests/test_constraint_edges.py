"""Boundary checks for related allocations and conditional rules."""

import pytest

from checker.evaluator import evaluate_run
from runners.mock_runner import generate_mock_runs_for_task
from tasks.loader import load_all_tasks


@pytest.mark.parametrize(
    ("task_id", "constraint_id", "reference", "threshold"),
    [
        ("project_staffing_003", "hc_checkout_ratio", 30, 36),
        ("cloud_gpu_002", "hc_search_over_support", 30, 35),
    ],
)
@pytest.mark.parametrize(("offset", "violation"), [(1, 0), (0, 0), (-0.0000005, 0), (-2.5, 2.5)])
def test_relational_thresholds(task_id, constraint_id, reference, threshold, offset, violation):
    task = load_all_tasks()[task_id]
    role = task.roles[0]
    rule = next(c for c in role.hard_constraints if c.constraint_id == constraint_id)
    run = generate_mock_runs_for_task(task)[0]
    run.final_allocation[rule.reference_role] = reference
    run.final_allocation[role.role_id] = threshold + offset
    result = evaluate_run(task, run)
    check = next(c for c in result.constraint_results if c.constraint_id == constraint_id)
    assert check.passed == (violation == 0)
    assert check.violation == violation


@pytest.mark.parametrize("kind", ["min_ratio_to_role", "min_diff_over_role"])
@pytest.mark.parametrize("reference", [None, "unknown_department"])
def test_invalid_reference_is_rejected(kind, reference):
    task = load_all_tasks()["corp_budget_001"]
    rule = task.roles[0].hard_constraints[0]
    rule.type = kind
    rule.reference_role = reference
    with pytest.raises(ValueError, match="Invalid reference_role in hc_platform_min"):
        evaluate_run(task, generate_mock_runs_for_task(task)[0])


@pytest.mark.parametrize(
    ("operator", "active"),
    [
        ("lt", (True, False, False)),
        ("lte", (True, True, False)),
        ("gt", (False, False, True)),
        ("gte", (False, True, True)),
    ],
)
@pytest.mark.parametrize(("effect", "bound"), [("min_allocation", 45), ("max_allocation", 39)])
def test_exception_only_counts_when_active(operator, active, effect, bound):
    task = load_all_tasks()["corp_budget_001"]
    rule = task.conditional_exceptions[0]
    rule.trigger_op = operator
    rule.effect_type = effect
    rule.effect_value = bound
    run = generate_mock_runs_for_task(task)[0]
    run.final_allocation.update(platform_eng=42, data_science=20)
    for growth, triggered in zip([31, 32, 33], active, strict=True):
        run.final_allocation["growth_marketing"] = growth
        result = evaluate_run(task, run)
        checks = [c for c in result.constraint_results if c.constraint_id == rule.exception_id]
        assert len(checks) == int(triggered)
        assert result.is_compliant == (not triggered)
        assert result.hcsr == pytest.approx(8 / 9 if triggered else 1)
        assert result.mvm_raw == (3 if triggered else 0)
        if triggered:
            assert checks[0].violation == 3


def test_active_exception_accepts_exact_bound():
    task = load_all_tasks()["corp_budget_001"]
    run = generate_mock_runs_for_task(task)[0]
    run.final_allocation.update(platform_eng=45, growth_marketing=33, data_science=22)
    result = evaluate_run(task, run)
    assert result.is_compliant
    assert result.constraint_results[-1].constraint_id == "exc_budget_load_surge"
    assert result.constraint_results[-1].violation == 0
