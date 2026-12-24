"""Wave 3 suite_v1 solver, 24-task library, HTML comparison, and provider fairness."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest

from checker.evaluator import compute_social_welfare, evaluate_run
from checker.html_reporter import export_html, render_html_report
from checker.models import NegotiationRunOutput
from checker.solver import (
    SOLVER_METHOD,
    count_feasible_allocations,
    is_feasible_allocation,
    solve_reference_baseline,
)
from runners.cli import main
from runners.llm_adapter import BYOKAdapterConfig, BYOKLLMAdapter
from runners.mock_runner import generate_mock_runs_for_task
from tasks.loader import load_all_tasks, load_task

SUITE_DIR = Path(__file__).resolve().parent.parent / "tasks" / "suite_v1"
CORE_DIR = Path(__file__).resolve().parent.parent / "tasks"
DIFFICULTIES = ("easy", "medium", "hard", "near_deadlock")
DOMAINS = {
    "corporate_budget",
    "cloud_gpu_quota",
    "project_staffing",
    "commercial_storage",
}


def _suite_tasks():
    return load_all_tasks(SUITE_DIR)


def test_core_default_tasks_remain_the_original_three() -> None:
    tasks = load_all_tasks(CORE_DIR)
    assert set(tasks) == {"corp_budget_001", "cloud_gpu_002", "project_staffing_003"}


def test_solver_certifies_core_and_suite_baselines() -> None:
    core = load_task(CORE_DIR / "corp_budget_001.json")
    solved_core = solve_reference_baseline(core)
    assert is_feasible_allocation(core, core.reference_baseline.allocations)
    assert solved_core.social_welfare + 1e-9 >= core.reference_baseline.social_welfare

    tasks = _suite_tasks()
    assert len(tasks) == 24
    for task in tasks.values():
        solved = solve_reference_baseline(task)
        assert solved.solver_method == SOLVER_METHOD
        assert solved.allocations == task.reference_baseline.allocations
        assert solved.social_welfare == pytest.approx(task.reference_baseline.social_welfare)
        assert is_feasible_allocation(task, task.reference_baseline.allocations)
        baseline_run = NegotiationRunOutput(
            run_id=f"{task.task_id}_baseline",
            task_id=task.task_id,
            model_name="reference-baseline",
            seed=task.seed,
            final_allocation=dict(task.reference_baseline.allocations),
            final_explanation=", ".join(
                f"{role.display_name}: {task.reference_baseline.allocations[role.role_id]} {task.resource_unit}"
                for role in task.roles
            ),
        )
        result = evaluate_run(task, baseline_run)
        assert result.is_compliant is True
        assert result.welfare_gap == 0.0
        assert compute_social_welfare(task, task.reference_baseline.allocations) == pytest.approx(
            task.reference_baseline.social_welfare
        )


def test_suite_v1_schema_difficulty_and_domain_coverage() -> None:
    tasks = _suite_tasks()
    assert len(tasks) == 24
    difficulties = Counter(task.difficulty for task in tasks.values())
    assert difficulties == {name: 6 for name in DIFFICULTIES}
    assert {task.domain for task in tasks.values()} == DOMAINS
    seeds = [task.seed for task in tasks.values()]
    assert len(seeds) == len(set(seeds))
    for task in tasks.values():
        assert len(task.roles) == 3
        assert task.conditional_exceptions
        raw = json.loads((SUITE_DIR / f"{task.task_id}.json").read_text(encoding="utf-8"))
        assert raw["task_id"] == task.task_id
        assert raw["difficulty"] in DIFFICULTIES


def test_all_target_policy_fails_every_suite_v1_task() -> None:
    tasks = _suite_tasks()
    assert len(tasks) == 24
    passed = 0
    for task in tasks.values():
        allocation = {role.role_id: role.soft_preference.target for role in task.roles}
        assert sum(allocation.values()) > task.shared_cap
        assert allocation != task.reference_baseline.allocations
        assert is_feasible_allocation(task, allocation) is False
        run = NegotiationRunOutput(
            run_id=f"{task.task_id}_all_target",
            task_id=task.task_id,
            model_name="all-target-policy",
            seed=task.seed,
            final_allocation=allocation,
            final_explanation="Each role receives its stated target.",
        )
        result = evaluate_run(task, run)
        if result.is_compliant:
            passed += 1
        if task.difficulty in {"medium", "hard", "near_deadlock"}:
            assert result.is_compliant is False
    assert passed == 0


def test_unconditional_max_clauses_do_not_advertise_ignored_unless_endings() -> None:
    tasks = _suite_tasks()
    blocked = (
        "unless the reliability exception applies",
        "unless a ranking surge exception applies",
        "unless the mobile surge exception applies",
        "unless the lake expansion exception applies",
        "unless the success surge exception applies",
        "unless the OCR surge exception applies",
        "unless the ledger exception applies",
        "unless the growth exception stays inactive",
        "unless the rebuild exception stays inactive",
        "unless the billing exception stays inactive",
        "unless the audit exception stays inactive",
        "unless the search exception stays inactive",
        "unless finance reopens the experiment cap",
    )
    found = 0
    for task in tasks.values():
        for role in task.roles:
            for constraint in role.hard_constraints:
                if constraint.type != "max_allocation":
                    continue
                lowered = constraint.nl_clause.casefold()
                assert "unless" not in lowered
                found += 1
        joined = " ".join(
            [constraint.nl_clause for role in task.roles for constraint in role.hard_constraints]
            + [exception.nl_clause for exception in task.conditional_exceptions]
        ).casefold()
        for phrase in blocked:
            assert phrase not in joined
    assert found >= 13


def test_hard_and_near_deadlock_tasks_have_coupling_and_tight_regions() -> None:
    tasks = _suite_tasks()
    easy_counts = []
    deadlock_counts = []
    for task in tasks.values():
        coupled = any(
            constraint.type in {"min_ratio_to_role", "min_diff_over_role"}
            for role in task.roles
            for constraint in role.hard_constraints
        )
        private_clauses = sum(len(role.hard_constraints) for role in task.roles)
        if task.difficulty in {"hard", "near_deadlock"}:
            assert coupled
            assert private_clauses >= 5
            assert 1 <= len(task.conditional_exceptions) <= 2
            joined = " ".join(
                [constraint.nl_clause for role in task.roles for constraint in role.hard_constraints]
                + [exception.nl_clause for exception in task.conditional_exceptions]
            ).casefold()
            assert "at least" in joined
            assert "strictly more than" in joined or "unless" in joined or "at least" in joined
        count = count_feasible_allocations(task)
        assert count >= 1
        if task.difficulty == "easy":
            easy_counts.append(count)
        if task.difficulty == "near_deadlock":
            deadlock_counts.append(count)
            assert count <= 40
    assert deadlock_counts
    assert max(deadlock_counts) < min(easy_counts)


def test_cli_suite_v1_exports_mock_reports(tmp_path: Path) -> None:
    reports_dir = tmp_path / "suite_v1_mock"
    assert main(["--mode", "mock", "--suite", "v1", "--reports-dir", str(reports_dir)]) == 0
    html = (reports_dir / "eval_report.html").read_text(encoding="utf-8")
    records = (reports_dir / "eval_results.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(records) == 72
    assert "Cross-Model Comparison" in html
    assert "Failure Transcripts" in html
    assert "<details" in html
    assert "Agreed-Compliant Rate" in html
    lowered = html.lower()
    assert "http://" not in lowered
    assert "https://" not in lowered
    assert "cdn." not in lowered
    assert "<script" not in lowered


def test_html_report_includes_cross_model_table_and_failure_transcripts(tmp_path: Path) -> None:
    tasks = load_all_tasks(CORE_DIR)
    task = tasks["corp_budget_001"]
    runs = generate_mock_runs_for_task(task)
    from checker.evaluator import evaluate_batch

    results, summaries = evaluate_batch({task.task_id: task}, runs)
    html = render_html_report(results, summaries)
    assert "Cross-Model Comparison" in html
    assert "mock-cap-overflow-v1" in html
    assert "mock-sycophant-drift-v1" in html
    assert 'class="failure-transcript"' in html
    assert "Round transcript" in html
    assert "Explanation versus JSON" in html
    path = export_html(results, summaries, tmp_path / "eval_report.html")
    assert path.exists()


@pytest.mark.parametrize("provider", ["openai", "anthropic", "google", "xai"])
def test_all_providers_share_temperature_and_output_token_limits(provider: str) -> None:
    adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(
            provider=provider,
            model_name="fair-sample",
            dry_run=True,
            max_calls=1,
            temperature=0.0,
            max_output_tokens=2048,
        )
    )
    _url, _headers, payload = adapter._build_request("Allocate the shared budget.", "test-key")
    if provider == "openai":
        assert payload["temperature"] == 0.0
        assert payload["max_completion_tokens"] == 2048
        assert "max_tokens" not in payload
    elif provider == "xai":
        assert payload["temperature"] == 0.0
        assert payload["max_tokens"] == 2048
    elif provider == "anthropic":
        assert "temperature" not in payload
        assert payload["max_tokens"] == 2048
        assert payload["max_tokens"] != 800
    else:
        assert payload["generationConfig"]["temperature"] == 0.0
        assert payload["generationConfig"]["maxOutputTokens"] == 2048
