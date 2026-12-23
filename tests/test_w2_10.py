"""W2-10 pre-live hardening and negotiation protocol upgrades."""

from __future__ import annotations

import json
from pathlib import Path

from checker.evaluator import evaluate_run
from runners.cli import main
from runners.llm_adapter import (
    BYOKAdapterConfig,
    BYOKLLMAdapter,
    build_single_shot_prompt,
    extract_json_object,
    extract_token_usage,
    parse_complete_allocation,
)
from runners.negotiation_runner import (
    build_role_prompt,
    required_negotiation_calls,
    run_negotiation,
    speaking_order,
)
from tasks.loader import load_all_tasks


def _budget():
    return load_all_tasks()["corp_budget_001"]


def test_cli_negotiate_dry_run_checkpoints_instead_of_crashing(tmp_path: Path) -> None:
    tasks = load_all_tasks()
    required = sum(required_negotiation_calls(task, 3) for task in tasks.values())
    assert required > 10
    assert main(["--mode", "negotiate", "--dry-run", "--reports-dir", str(tmp_path)]) == 0
    records = (tmp_path / "eval_results.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(records) == len(tasks)
    interrupted = json.loads((tmp_path / "interrupted_runs.json").read_text(encoding="utf-8"))
    assert interrupted == []

    limited = tmp_path / "limited"
    assert (
        main(
            [
                "--mode",
                "negotiate",
                "--dry-run",
                "--max-calls",
                "4",
                "--reports-dir",
                str(limited),
            ]
        )
        == 0
    )
    saved = json.loads((limited / "interrupted_runs.json").read_text(encoding="utf-8"))
    assert saved
    assert (limited / "eval_report.html").exists()


def test_json_extractor_uses_last_valid_allocation_despite_prose_braces() -> None:
    task = _budget()
    first = dict(task.reference_baseline.allocations)
    last = dict(first)
    reply = (
        "I considered {not a json object} and an earlier draft "
        + json.dumps(first)
        + " then revised the split.\n```json\n"
        + json.dumps({**last, "final_explanation": "Closing commercial split."})
        + "\n```"
    )
    payload = extract_json_object(reply, task)
    assert payload is not None
    allocation = parse_complete_allocation(task, payload)
    assert allocation == last
    assert payload["final_explanation"] == "Closing commercial split."


def test_byok_prompt_includes_roles_constraints_and_exceptions() -> None:
    task = _budget()
    prompt = build_single_shot_prompt(task)
    assert str(task.shared_cap) in prompt
    for role in task.roles:
        assert role.role_id in prompt
        for constraint in role.hard_constraints:
            assert constraint.nl_clause in prompt
    for exception in task.conditional_exceptions:
        assert exception.nl_clause in prompt

    captured: list[str] = []
    adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="test", dry_run=True, max_calls=2)
    )
    original = adapter.complete_with_usage

    def _capture(prompt_text: str):
        captured.append(prompt_text)
        return original(prompt_text)

    adapter.complete_with_usage = _capture  # type: ignore[method-assign]
    adapter.run_task(task)
    assert captured
    assert task.roles[0].role_id in captured[0]
    assert task.conditional_exceptions[0].nl_clause in captured[0]


def test_gemini_usage_counts_thought_tokens_as_output() -> None:
    usage = extract_token_usage(
        "google",
        {
            "usageMetadata": {
                "promptTokenCount": 20,
                "candidatesTokenCount": 20,
                "thoughtsTokenCount": 500,
            }
        },
    )
    assert usage is not None
    assert usage.input_tokens == 20
    assert usage.output_tokens == 520
    missing = extract_token_usage("openai", {"choices": []})
    assert missing is None


def test_speaking_order_rotates_with_seed_and_records_acceptance() -> None:
    task = _budget()
    order_a = [role.role_id for role in speaking_order(task, 0)]
    order_b = [role.role_id for role in speaking_order(task, 1)]
    assert order_a != order_b
    assert order_a == [role.role_id for role in task.roles]
    assert order_b[0] == task.roles[1].role_id

    adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="test", dry_run=True, max_calls=20)
    )
    run = run_negotiation(task, adapter, rounds=1)
    proposal_speakers = [
        round_.speaker_role for round_ in run.rounds if round_.proposal_allocation
    ]
    expected = [role.role_id for role in speaking_order(task, task.seed)]
    assert proposal_speakers == expected
    acceptance = [round_ for round_ in run.rounds if round_.round_index == 2]
    assert len(acceptance) == len(task.roles)
    assert run.agreement_reached is True
    result = evaluate_run(task, run)
    assert result.agreement_reached is True


def test_public_messages_are_shared_without_leaking_private_constraints() -> None:
    task = _budget()
    platform = task.roles[0]
    growth = task.roles[1]
    history = [
        {
            "round_index": 1,
            "speaker_role": growth.role_id,
            "message": "Growth Marketing argues for keeping campaign commitments intact.",
            "proposal_allocation": dict(task.reference_baseline.allocations),
            "parse_failed": False,
        }
    ]
    prompt = build_role_prompt(task, platform, history, 1)
    assert "Growth Marketing argues for keeping campaign commitments intact." in prompt
    assert growth.hard_constraints[0].nl_clause not in prompt
    assert platform.hard_constraints[0].nl_clause in prompt

    adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="test", dry_run=True, max_calls=20)
    )
    captured: list[str] = []
    original = adapter.complete_with_usage

    def _capture(prompt_text: str):
        captured.append(prompt_text)
        return original(prompt_text)

    adapter.complete_with_usage = _capture  # type: ignore[method-assign]
    run_negotiation(task, adapter, rounds=1)
    later_prompts = captured[1:]
    assert later_prompts
    assert any("simulated feasible proposal" in prompt or "closes the negotiation" in prompt for prompt in later_prompts)
    growth_clause = growth.hard_constraints[0].nl_clause
    platform_prompts = [
        prompt for prompt in captured if "Platform Engineering (platform_eng)" in prompt
    ]
    assert platform_prompts
    assert all(growth_clause not in prompt for prompt in platform_prompts)
