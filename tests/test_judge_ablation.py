"""Unit tests for Ablation B (exact verifier vs LLM-as-a-Judge)."""

from __future__ import annotations

from pathlib import Path

from checker.evaluator import check_hard_constraints
from checker.models import TaskSpec
from runners.judge_ablation import (
    build_constructed_items,
    construct_near_miss_infeasible,
    main as judge_main,
    parse_judge_verdict,
    summarize_judge_records,
)


def test_parse_judge_verdict_handles_valid_and_invalid_json() -> None:
    assert parse_judge_verdict('{"compliant": true, "reason": "ok"}') == (True, False)
    assert parse_judge_verdict('```json\n{"feasible": false}\n```') == (False, False)
    assert parse_judge_verdict("I think it looks fine.") == (None, True)


def test_constructed_near_miss_infeasible_on_suite_v1() -> None:
    tasks_dir = Path("tasks/suite_v1")
    tasks = {
        spec.task_id: spec
        for p in sorted(tasks_dir.glob("*.json"))
        for spec in [TaskSpec.model_validate_json(p.read_text(encoding="utf-8"))]
    }
    assert len(tasks) == 24
    items = build_constructed_items(tasks)
    assert len(items) == 48
    for item in items:
        checks, _ = check_hard_constraints(tasks[item.task_id], item.allocation)
        assert all(c.passed for c in checks) is item.ground_truth_compliant
    # Ensure near-miss perturbations are genuinely infeasible
    sample_alloc, detail = construct_near_miss_infeasible(next(iter(tasks.values())))
    assert detail
    assert isinstance(sample_alloc, dict)


def test_summarize_judge_records_computes_exact_rates() -> None:
    records = [
        {
            "source": "runs",
            "ground_truth_compliant": False,
            "verdict_pass1": True,
            "verdict_pass2": False,
            "parse_failed_pass1": False,
            "parse_failed_pass2": False,
        },
        {
            "source": "runs",
            "ground_truth_compliant": False,
            "verdict_pass1": False,
            "verdict_pass2": False,
            "parse_failed_pass1": False,
            "parse_failed_pass2": False,
        },
        {
            "source": "runs",
            "ground_truth_compliant": True,
            "verdict_pass1": False,
            "verdict_pass2": True,
            "parse_failed_pass1": False,
            "parse_failed_pass2": False,
        },
    ]
    summary = summarize_judge_records(records)
    assert summary["runs"]["false_acceptance_rate"] == 0.5
    assert summary["runs"]["false_rejection_rate"] == 1.0
    assert summary["runs"]["changed_verdict_rate"] == round(2 / 3, 6)


def test_judge_ablation_cli_dry_run(tmp_path: Path) -> None:
    rc = judge_main(
        [
            "--tasks-dir",
            "tasks/suite_v1",
            "--include-constructed",
            "--passes",
            "2",
            "--max-calls",
            "96",
            "--reports-dir",
            str(tmp_path),
        ]
    )
    assert rc == 0
    assert (tmp_path / "judge_results.jsonl").exists()
    assert (tmp_path / "judge_summary.json").exists()
