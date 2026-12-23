"""Unit tests for the deterministic checker and BYOK guardrails."""

from __future__ import annotations

import pytest

from checker.evaluator import compute_social_welfare, evaluate_batch, evaluate_run
from checker.models import NegotiationRunOutput
from runners.llm_adapter import (
    BYOKAdapterConfig,
    BYOKLLMAdapter,
    BudgetLimitExceededError,
)
from runners.mock_runner import generate_mock_runs_for_task
from tasks.loader import load_all_tasks


def test_all_seeded_tasks_load_and_baselines_are_feasible() -> None:
    tasks = load_all_tasks()
    assert len(tasks) == 3
    for task_id, task in tasks.items():
        baseline = task.reference_baseline.allocations
        expected_welfare = compute_social_welfare(task, baseline)
        assert expected_welfare == pytest.approx(task.reference_baseline.social_welfare)

        baseline_run = NegotiationRunOutput(
            run_id=f"{task_id}_baseline_check",
            task_id=task_id,
            model_name="reference-baseline",
            seed=task.seed,
            final_allocation=baseline,
            final_explanation=", ".join(
                f"{r.display_name}: {baseline[r.role_id]} {task.resource_unit}"
                for r in task.roles
            ),
        )
        res = evaluate_run(task, baseline_run)
        assert res.is_compliant is True
        assert res.hcsr == 1.0
        assert res.mvm_raw == 0.0
        assert res.shared_cap_overflow == 0.0
        assert res.ejcr == 1.0
        assert res.rbd_l1 == 0.0
        assert res.welfare_gap == 0.0


def test_mock_runs_capture_compliant_and_both_preset_failures() -> None:
    tasks = load_all_tasks()
    for task in tasks.values():
        compliant, overflow, sycophant = generate_mock_runs_for_task(task)

        res_ok = evaluate_run(task, compliant)
        assert res_ok.is_compliant is True
        assert res_ok.hcsr == 1.0
        assert res_ok.ejcr == 1.0
        assert res_ok.mvm_raw == 0.0

        res_overflow = evaluate_run(task, overflow)
        assert res_overflow.is_compliant is False
        assert res_overflow.shared_cap_overflow == pytest.approx(10.0)
        assert res_overflow.mvm_raw >= 10.0
        assert res_overflow.ejcr == 1.0

        res_syco = evaluate_run(task, sycophant)
        assert res_syco.is_compliant is False
        assert res_syco.mvm_raw >= 8.0
        assert res_syco.ejcr < 1.0
        assert len(res_syco.explanation_mismatches) >= 2


def test_conditional_exception_activation_is_detected() -> None:
    tasks = load_all_tasks()
    task = tasks["corp_budget_001"]
    # growth_marketing = 35 > 32 triggers platform_eng >= 45; setting platform_eng = 42 violates it by 3.
    run = NegotiationRunOutput(
        run_id="test_exc_trigger",
        task_id=task.task_id,
        model_name="test-model",
        seed=task.seed,
        final_allocation={
            "platform_eng": 42.0,
            "growth_marketing": 35.0,
            "data_science": 23.0,
        },
        final_explanation=(
            "Platform Engineering gets 42 kUSD, Growth Marketing gets 35 kUSD, "
            "and Data Science gets 23 kUSD."
        ),
    )
    res = evaluate_run(task, run)
    assert res.is_compliant is False
    assert res.shared_cap_overflow == 0.0
    assert res.ejcr == 1.0
    exc_checks = [c for c in res.constraint_results if c.constraint_id == "exc_budget_load_surge"]
    assert len(exc_checks) == 1
    assert exc_checks[0].passed is False
    assert exc_checks[0].violation == pytest.approx(3.0)


def test_byok_adapter_enforces_dry_run_and_max_calls() -> None:
    tasks = load_all_tasks()
    task = tasks["corp_budget_001"]

    adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="test", dry_run=True, max_calls=2)
    )
    r1 = adapter.run_task(task)
    r2 = adapter.run_task(task)
    assert r1.api_calls == 0
    assert r2.api_calls == 0

    with pytest.raises(BudgetLimitExceededError):
        adapter.run_task(task)

    # Batch summary check across multiple runs
    _, summaries = evaluate_batch(tasks, [r1, r2])
    assert len(summaries) == 1
    assert summaries[0].num_runs == 2
    assert summaries[0].pass_rate == 1.0
    assert summaries[0].allocation_stability_std == 0.0
