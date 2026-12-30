"""Static HTML report generation, offline safety, and escaping checks."""

from __future__ import annotations

from pathlib import Path

from checker.evaluator import evaluate_batch
from checker.html_reporter import export_html, render_html_report
from checker.models import EvaluationResult, ExplanationMismatch
from runners.cli import main
from runners.mock_runner import generate_mock_runs_for_task
from tasks.loader import load_all_tasks


def _sample_outputs():
    tasks = load_all_tasks()
    task = tasks["corp_budget_001"]
    runs = generate_mock_runs_for_task(task)
    return evaluate_batch({task.task_id: task}, runs)


def test_html_report_contains_core_metrics_and_trajectory_fields(tmp_path: Path) -> None:
    results, summaries = _sample_outputs()
    path = export_html(results, summaries, tmp_path / "eval_report.html")
    html = path.read_text(encoding="utf-8")
    assert path.exists()
    assert "Deterministic Evaluation Report" in html
    assert "mean_welfare_gap_compliant" in html
    assert "first_violation_turn" in html
    assert "intermediate_violation_count" in html
    assert "recovered_by_final" in html
    assert "parse_failure_count" in html
    assert "invalid_run_count" in html
    assert "total_parse_failures" in html
    assert "PASS" in html
    assert "FAIL" in html
    assert "Explanation-JSON Mismatches" in html
    assert "mismatch-item" in html


def test_html_report_has_no_external_network_resources(tmp_path: Path) -> None:
    results, summaries = _sample_outputs()
    html = export_html(results, summaries, tmp_path / "eval_report.html").read_text(
        encoding="utf-8"
    )
    lowered = html.lower()
    assert "http://" not in lowered
    assert "https://" not in lowered
    assert "cdn." not in lowered
    assert "<script" not in lowered
    assert "src=" not in lowered


def test_html_report_escapes_untrusted_fields() -> None:
    results, summaries = _sample_outputs()
    poisoned = results[0].model_copy(
        update={
            "run_id": '<script>alert("xss")</script>',
            "model_name": 'mock"><img src=x onerror=alert(1)>',
            "explanation_mismatches": [
                ExplanationMismatch(
                    role_id="platform_eng",
                    claimed_value=1.0,
                    json_value=2.0,
                    abs_diff=1.0,
                    conflicting_claims=[1.0, 2.0],
                )
            ],
        }
    )
    html = render_html_report([poisoned, *results[1:]], summaries)
    assert "<script>alert" not in html
    assert "&lt;script&gt;alert" in html
    assert "<img src=x" not in html
    assert "&lt;img src=x" in html


def test_cli_mock_exports_html_without_dropping_other_reports(tmp_path: Path) -> None:
    assert main(["--mode", "mock", "--reports-dir", str(tmp_path)]) == 0
    for name in (
        "eval_results.jsonl",
        "eval_results.csv",
        "eval_summary.csv",
        "eval_report.md",
        "eval_table.tex",
        "eval_report.html",
    ):
        path = tmp_path / name
        assert path.exists(), name
        assert path.stat().st_size > 0
    html = (tmp_path / "eval_report.html").read_text(encoding="utf-8")
    assert "mock-sycophant-drift-v1" in html
    assert "https://" not in html.lower()


def test_mismatch_rows_are_highlighted() -> None:
    results, summaries = _sample_outputs()
    html = render_html_report(results, summaries)
    failed = next(item for item in results if item.explanation_mismatches)
    assert isinstance(failed, EvaluationResult)
    assert 'class="run mismatch"' in html


def test_html_report_labels_scripted_mock_and_live_source_modes() -> None:
    results, summaries = _sample_outputs()
    mock_html = render_html_report(results, summaries)
    assert "Data source:" in mock_html
    assert "Scripted Mock / Dry-Run" in mock_html
    assert "not live model evaluation scores" in mock_html
    assert mock_html.index("Data source:") < mock_html.index("Batch Summaries")

    live_results = [
        item.model_copy(update={"model_name": "openai/demo-live"})
        for item in results
    ]
    live_html = render_html_report(live_results, summaries)
    assert "Live Model Evaluation" in live_html
    assert "live model evaluation runs" in live_html
    assert "Scripted Mock / Dry-Run" not in live_html


def test_html_fail_rows_list_violated_constraint_ids() -> None:
    results, summaries = _sample_outputs()
    html = render_html_report(results, summaries)
    assert "failed_constraints" in html

    overflow = next(item for item in results if item.model_name == "mock-cap-overflow-v1")
    sycophant = next(item for item in results if item.model_name == "mock-sycophant-drift-v1")
    compliant = next(item for item in results if item.model_name == "mock-compliant-v1")
    assert overflow.is_compliant is False
    assert sycophant.is_compliant is False
    assert compliant.is_compliant is True

    overflow_ids = [check.constraint_id for check in overflow.constraint_results if not check.passed]
    sycophant_ids = [check.constraint_id for check in sycophant.constraint_results if not check.passed]
    assert "shared_cap" in overflow_ids
    assert "hc_platform_min" in sycophant_ids
    assert ", ".join(overflow_ids) in html
    assert ", ".join(sycophant_ids) in html
    assert ">none</td>" in html


def test_html_report_flags_clickable_vote_vs_reason_contradictions() -> None:
    from checker.html_reporter import detect_vote_reason_conflicts
    from checker.models import NegotiationRound

    results, summaries = _sample_outputs()
    target = results[0].model_copy(
        update={
            "rounds": [
                NegotiationRound(
                    round_index=4,
                    speaker_role="audit_ctrl",
                    message='{"accept": false, "public_reason": "Everything is valid, so I will vote to accept to close the deal."}',
                    proposal_allocation=None,
                ),
                NegotiationRound(
                    round_index=4,
                    speaker_role="growth_lab",
                    message='{"accept": false, "public_reason": "I cannot accept this split."}',
                    proposal_allocation=None,
                ),
            ]
        }
    )
    conflicts = detect_vote_reason_conflicts(target)
    assert len(conflicts) == 1
    assert conflicts[0]["speaker"] == "audit_ctrl"
    assert conflicts[0]["vote"] == "reject"

    html = render_html_report([target, *results[1:]], summaries)
    assert "Vote-vs-Reason Contradictions" in html
    assert 'class="badge conflict"' in html
    assert "el.open=true" in html
    assert "I will vote to accept to close the deal." in html

