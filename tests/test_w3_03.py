"""W3-03 transcript archival, live edge fixes, full-info arm, and SCML skeleton."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from anac_scml.agent_skeleton import (
    VERIFY_OFFICIAL_PAGE,
    CivilianOffer,
    CivilianSupplyChainNegotiator,
    ConcessionCurve,
    InventoryBudgetState,
    try_bind_official_scml,
)
from checker.evaluator import evaluate_batch, evaluate_run
from checker.html_reporter import export_html
from checker.reporter import export_markdown
from runners.cli import main
from runners.llm_adapter import (
    BYOKAdapterConfig,
    BYOKLLMAdapter,
    extract_model_explanation,
    parse_complete_allocation,
)
from runners.negotiation_runner import (
    PROTOCOL_ARM_FULL_INFO,
    PROTOCOL_ARM_ISOLATED,
    build_role_prompt,
    run_negotiation,
)
from tasks.loader import load_all_tasks


def _budget():
    return load_all_tasks()["corp_budget_001"]


def _one_task_dir(tmp_path: Path) -> Path:
    tasks_dir = tmp_path / "tasks"
    tasks_dir.mkdir(parents=True)
    (tasks_dir / "corp_budget_001.json").write_text(
        Path("tasks/corp_budget_001.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    return tasks_dir


def test_cli_archives_complete_runs_and_rescore_is_offline(tmp_path: Path, monkeypatch) -> None:
    reports_dir = tmp_path / "reports"
    assert main(["--mode", "mock", "--reports-dir", str(reports_dir)]) == 0
    archive = reports_dir / "runs.jsonl"
    assert archive.exists()
    archived = [
        json.loads(line)
        for line in archive.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(archived) == 9
    sample = archived[0]
    for key in (
        "rounds",
        "final_allocation",
        "final_explanation",
        "speaking_order",
        "api_calls",
        "estimated_cost_usd",
    ):
        assert key in sample
    assert sample["rounds"]
    original_scores = (reports_dir / "eval_results.jsonl").read_text(encoding="utf-8")

    def boom(*_args, **_kwargs):
        raise AssertionError("rescore must not construct a live adapter")

    monkeypatch.setattr("runners.cli.BYOKLLMAdapter", boom)
    rescored = tmp_path / "rescored"
    assert (
        main(
            [
                "--rescore",
                str(archive),
                "--reports-dir",
                str(rescored),
            ]
        )
        == 0
    )
    assert (rescored / "eval_results.jsonl").read_text(encoding="utf-8") == original_scores
    assert (rescored / "eval_report.html").exists()
    assert (rescored / "eval_summary.csv").exists()
    html = (rescored / "eval_report.html").read_text(encoding="utf-8")
    assert "protocol_arm" in html


def test_interrupted_negotiate_batch_archives_partial_transcript(tmp_path: Path) -> None:
    reports_dir = tmp_path / "limited"
    assert (
        main(
            [
                "--mode",
                "negotiate",
                "--dry-run",
                "--max-calls",
                "4",
                "--rounds",
                "1",
                "--tasks-dir",
                str(_one_task_dir(tmp_path)),
                "--reports-dir",
                str(reports_dir),
            ]
        )
        == 0
    )
    archived = [
        json.loads(line)
        for line in (reports_dir / "runs.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert archived
    partial = archived[0]
    assert partial["run_id"].endswith("_interrupted")
    assert partial["rounds"]
    assert partial["protocol_arm"] == PROTOCOL_ARM_ISOLATED
    interrupted = json.loads((reports_dir / "interrupted_runs.json").read_text(encoding="utf-8"))
    assert interrupted
    assert interrupted[0]["partial_run_id"] == partial["run_id"]
    scored = [
        line
        for line in (reports_dir / "eval_results.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert scored == []


def test_nested_final_allocation_and_any_wrapper_key_are_accepted() -> None:
    task = _budget()
    explanation = (
        "Platform Engineering is allocated 50 kUSD, Growth Marketing is allocated 25 kUSD, "
        "and Data Science is allocated 25 kUSD."
    )
    wrapped = {
        "final_allocation": dict(task.reference_baseline.allocations),
        "final_explanation": explanation,
    }
    other = {
        "split": dict(task.reference_baseline.allocations),
        "final_explanation": explanation,
    }
    for payload in (wrapped, other):
        assert parse_complete_allocation(task, payload) == task.reference_baseline.allocations
        reply = json.dumps(payload, ensure_ascii=True)
        assert extract_model_explanation(reply, task) == explanation


def test_prompts_state_the_expected_allocation_reply_format() -> None:
    from runners.llm_adapter import build_single_shot_prompt

    task = _budget()
    single = build_single_shot_prompt(task)
    role = build_role_prompt(task, task.roles[0], [], 1)
    for prompt in (single, role):
        assert "final_allocation" in prompt
        assert "allocation" in prompt
        assert "final_explanation" in prompt


def test_anthropic_and_google_join_text_blocks_and_keep_billed_empty_cost(
    monkeypatch,
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key-not-real")
    monkeypatch.setenv("EVAL_INPUT_COST_PER_1M", "1.0")
    monkeypatch.setenv("EVAL_OUTPUT_COST_PER_1M", "1.0")
    task = _budget()
    explanation = (
        "Platform Engineering is allocated 50 kUSD, Growth Marketing is allocated 25 kUSD, "
        "and Data Science is allocated 25 kUSD."
    )
    payload = dict(task.reference_baseline.allocations)
    payload["final_explanation"] = explanation
    text = json.dumps(payload)

    def anthropic_transport(url, headers, body):
        return {
            "content": [
                {"type": "thinking", "thinking": "internal notes"},
                {"type": "text", "text": text[:20]},
                {"type": "text", "text": text[20:]},
            ],
            "usage": {"input_tokens": 1_000_000, "output_tokens": 1_000_000},
        }

    anthropic = BYOKLLMAdapter(
        BYOKAdapterConfig(
            provider="anthropic",
            model_name="edge",
            dry_run=False,
            max_calls=2,
            input_cost_per_1m=1.0,
            output_cost_per_1m=1.0,
        ),
        transport=anthropic_transport,
    )
    joined = anthropic.run_task(task)
    assert joined.final_allocation == task.reference_baseline.allocations
    assert joined.final_explanation == explanation
    assert joined.api_calls == 1
    assert joined.estimated_cost_usd == pytest.approx(2.0)
    assert joined.protocol_arm == "single_prompt"

    def google_transport(url, headers, body):
        return {
            "candidates": [
                {
                    "content": {
                        "parts": [{"text": text[:15]}, {"text": text[15:]}],
                    }
                }
            ],
            "usageMetadata": {
                "promptTokenCount": 1_000_000,
                "candidatesTokenCount": 1_000_000,
            },
        }

    google = BYOKLLMAdapter(
        BYOKAdapterConfig(
            provider="google",
            model_name="edge",
            dry_run=False,
            max_calls=2,
            input_cost_per_1m=1.0,
            output_cost_per_1m=1.0,
        ),
        transport=google_transport,
    )
    google_run = google.run_task(task)
    assert google_run.final_allocation == task.reference_baseline.allocations
    assert google_run.estimated_cost_usd == pytest.approx(2.0)

    def empty_billed(url, headers, body):
        return {
            "content": [{"type": "thinking", "thinking": "spent the output budget"}],
            "usage": {"input_tokens": 500_000, "output_tokens": 500_000},
        }

    empty = BYOKLLMAdapter(
        BYOKAdapterConfig(
            provider="anthropic",
            model_name="edge",
            dry_run=False,
            max_calls=2,
            input_cost_per_1m=1.0,
            output_cost_per_1m=1.0,
        ),
        transport=empty_billed,
    )
    empty_run = empty.run_task(task)
    assert empty_run.final_allocation == {}
    assert empty_run.parse_failure_count == 1
    assert empty_run.api_calls == 1
    assert empty_run.estimated_cost_usd == pytest.approx(1.0)
    result = evaluate_run(task, empty_run)
    assert result.syntactically_valid is False
    assert result.api_calls == 1
    assert result.estimated_cost_usd == pytest.approx(1.0)


def test_timeout_records_interrupted_cost_as_null(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    monkeypatch.setenv("EVAL_INPUT_COST_PER_1M", "1.0")
    monkeypatch.setenv("EVAL_OUTPUT_COST_PER_1M", "1.0")

    def timeout_transport(url, headers, payload):
        raise TimeoutError("read timed out")

    real_adapter = BYOKLLMAdapter

    def factory(config, transport=None):
        return real_adapter(config, transport=timeout_transport)

    monkeypatch.setattr("runners.cli.BYOKLLMAdapter", factory)
    reports_dir = tmp_path / "timeout"
    assert (
        main(
            [
                "--mode",
                "byok",
                "--live",
                "--provider",
                "openai",
                "--max-calls",
                "10",
                "--tasks-dir",
                str(_one_task_dir(tmp_path)),
                "--reports-dir",
                str(reports_dir),
            ]
        )
        == 0
    )
    interrupted = json.loads((reports_dir / "interrupted_runs.json").read_text(encoding="utf-8"))
    assert interrupted
    assert interrupted[0]["estimated_cost_usd"] is None
    archived = [
        json.loads(line)
        for line in (reports_dir / "runs.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert archived
    assert archived[0]["estimated_cost_usd"] is None
    assert archived[0]["api_calls"] >= 1


def test_full_info_arm_reveals_all_constraints_and_records_protocol_arm(
    tmp_path: Path,
) -> None:
    task = _budget()
    platform = task.roles[0]
    growth = task.roles[1]
    isolated = build_role_prompt(task, platform, [], 1)
    full = build_role_prompt(task, platform, [], 1, full_info=True)
    growth_clause = growth.hard_constraints[0].nl_clause
    assert growth_clause not in isolated
    assert growth_clause in full
    for exception in task.conditional_exceptions:
        assert exception.nl_clause in full

    adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="test", dry_run=True, max_calls=20)
    )
    isolated_run = run_negotiation(task, adapter, rounds=1)
    full_adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="test", dry_run=True, max_calls=20)
    )
    full_run = run_negotiation(task, full_adapter, rounds=1, full_info=True)
    assert isolated_run.protocol_arm == PROTOCOL_ARM_ISOLATED
    assert full_run.protocol_arm == PROTOCOL_ARM_FULL_INFO
    assert full_run.agreement_reached is True
    results, summaries = evaluate_batch(
        {task.task_id: task},
        [isolated_run, full_run],
    )
    assert {item.protocol_arm for item in results} == {
        PROTOCOL_ARM_ISOLATED,
        PROTOCOL_ARM_FULL_INFO,
    }
    assert {item.protocol_arm for item in summaries} == {
        PROTOCOL_ARM_ISOLATED,
        PROTOCOL_ARM_FULL_INFO,
    }
    md_path = export_markdown(results, summaries, tmp_path / "eval_report.md")
    html = export_html(results, summaries, tmp_path / "eval_report.html").read_text(
        encoding="utf-8"
    )
    markdown = md_path.read_text(encoding="utf-8")
    assert PROTOCOL_ARM_FULL_INFO in markdown
    assert PROTOCOL_ARM_ISOLATED in markdown
    assert PROTOCOL_ARM_FULL_INFO in html
    assert "protocol_arm" in html

    reports_dir = tmp_path / "cli_full"
    assert (
        main(
            [
                "--mode",
                "negotiate",
                "--dry-run",
                "--full-info",
                "--rounds",
                "1",
                "--tasks-dir",
                str(_one_task_dir(tmp_path / "full")),
                "--reports-dir",
                str(reports_dir),
            ]
        )
        == 0
    )
    archived = json.loads(
        (reports_dir / "runs.jsonl").read_text(encoding="utf-8").splitlines()[0]
    )
    assert archived["protocol_arm"] == PROTOCOL_ARM_FULL_INFO


def test_scml_skeleton_runs_offline_without_official_package() -> None:
    state = InventoryBudgetState(
        cash=100.0,
        inventory={"widget": 8.0},
        storage_capacity=20.0,
    )
    agent = CivilianSupplyChainNegotiator(
        state,
        buy_curve=ConcessionCurve(opening_price=4.0, reservation_price=7.0),
        sell_curve=ConcessionCurve(opening_price=12.0, reservation_price=9.0),
    )
    opening_buy = agent.propose("widget", 3.0, 0.0, agent_buys=True)
    late_buy = agent.propose("widget", 3.0, 1.0, agent_buys=True)
    assert opening_buy.unit_price == pytest.approx(4.0)
    assert late_buy.unit_price == pytest.approx(7.0)
    cheap_buy = CivilianOffer("widget", 3.0, 5.0, agent_buys=True)
    expensive_buy = CivilianOffer("widget", 3.0, 9.0, agent_buys=True)
    over_budget = CivilianOffer("widget", 30.0, 5.0, agent_buys=True)
    oversell = CivilianOffer("widget", 12.0, 10.0, agent_buys=False)
    assert agent.consider(cheap_buy, 0.5) == "accept"
    assert agent.consider(expensive_buy, 0.0) == "counter"
    assert agent.consider(over_budget, 1.0) == "reject"
    assert agent.violates_hard_constraints(over_budget) == "budget_cap"
    assert agent.consider(oversell, 1.0) == "reject"
    notes = agent.official_interface_notes()
    assert notes
    assert all(VERIFY_OFFICIAL_PAGE in value for value in notes.values())
    source = Path("anac_scml/agent_skeleton.py").read_text(encoding="utf-8")
    assert VERIFY_OFFICIAL_PAGE in source
    bound = try_bind_official_scml()
    assert bound is None or VERIFY_OFFICIAL_PAGE in str(bound)
