"""W4-03 token archive, rescore reprice, and currency-only bare k suffix."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from checker.evaluator import extract_explanation_claims
from runners.cli import main
from runners.llm_adapter import BYOKAdapterConfig, BYOKLLMAdapter
from runners.negotiation_runner import run_negotiation
from tasks.loader import load_all_tasks, load_task_hashes


def _budget():
    return load_all_tasks()["corp_budget_001"]


def _gpu():
    return load_all_tasks()["cloud_gpu_002"]


def _baseline_json(task, explanation: str | None = None) -> str:
    payload = dict(task.reference_baseline.allocations)
    if explanation is not None:
        payload["final_explanation"] = explanation
    return json.dumps(payload)


def _one_task_dir(tmp_path: Path) -> Path:
    tasks_dir = tmp_path / "tasks"
    tasks_dir.mkdir(parents=True)
    (tasks_dir / "corp_budget_001.json").write_text(
        Path("tasks/corp_budget_001.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    return tasks_dir


def test_live_run_archives_token_counts_on_round_and_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    monkeypatch.setenv("EVAL_INPUT_COST_PER_1M", "1.0")
    monkeypatch.setenv("EVAL_OUTPUT_COST_PER_1M", "1.0")
    task = _budget()
    explanation = (
        "Platform Engineering is allocated 50 kUSD, Growth Marketing is allocated 25 kUSD, "
        "and Data Science is allocated 25 kUSD."
    )

    def transport(url, headers, payload):
        return {
            "model": "gpt-4.1-2026-04-14",
            "choices": [
                {
                    "message": {"content": _baseline_json(task, explanation)},
                    "finish_reason": "stop",
                }
            ],
            "usage": {"prompt_tokens": 1200, "completion_tokens": 340},
        }

    run = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="gpt-4.1", dry_run=False, max_calls=2),
        transport=transport,
    ).run_task(task)
    assert run.rounds[0].input_tokens == 1200
    assert run.rounds[0].output_tokens == 340
    assert run.input_tokens == 1200
    assert run.output_tokens == 340
    assert run.estimated_cost_usd == pytest.approx(0.00154)


def test_google_thought_tokens_are_archived_in_output_tokens(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key-not-real")
    task = _budget()
    explanation = (
        "Platform Engineering is allocated 50 kUSD, Growth Marketing is allocated 25 kUSD, "
        "and Data Science is allocated 25 kUSD."
    )

    def transport(url, headers, payload):
        return {
            "modelVersion": "gemini-2.5-flash-lite-001",
            "candidates": [
                {
                    "finishReason": "STOP",
                    "content": {"parts": [{"text": _baseline_json(task, explanation)}]},
                }
            ],
            "usageMetadata": {
                "promptTokenCount": 20,
                "candidatesTokenCount": 20,
                "thoughtsTokenCount": 500,
            },
        }

    run = BYOKLLMAdapter(
        BYOKAdapterConfig(
            provider="google", model_name="gemini-2.5-flash-lite", dry_run=False, max_calls=2
        ),
        transport=transport,
    ).run_task(task)
    assert run.rounds[0].input_tokens == 20
    assert run.rounds[0].output_tokens == 520
    assert run.input_tokens == 20
    assert run.output_tokens == 520


def test_negotiation_sums_token_counts_across_rounds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    task = _budget()
    explanation = (
        "Platform Engineering is allocated 50 kUSD, Growth Marketing is allocated 25 kUSD, "
        "and Data Science is allocated 25 kUSD."
    )
    replies = [_baseline_json(task)] * (len(task.roles) - 1)
    replies.append(_baseline_json(task, explanation))
    replies.extend([json.dumps({"accept": True})] * len(task.roles))

    def transport(url, headers, payload):
        return {
            "choices": [{"message": {"content": replies.pop(0)}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 4},
        }

    run = run_negotiation(
        task,
        BYOKLLMAdapter(
            BYOKAdapterConfig(provider="openai", model_name="gpt-4.1", dry_run=False, max_calls=12),
            transport=transport,
        ),
        rounds=1,
    )
    assert len(run.rounds) == 2 * len(task.roles)
    assert all(item.input_tokens == 10 and item.output_tokens == 4 for item in run.rounds)
    assert run.input_tokens == 10 * len(run.rounds)
    assert run.output_tokens == 4 * len(run.rounds)


def test_timeout_retry_keeps_successful_reply_tokens_when_cost_is_unknown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    monkeypatch.setenv("EVAL_INPUT_COST_PER_1M", "1.0")
    monkeypatch.setenv("EVAL_OUTPUT_COST_PER_1M", "1.0")
    monkeypatch.setattr("runners.llm_adapter.time.sleep", lambda _seconds: None)
    attempts = {"count": 0}
    task = _budget()
    payload = dict(task.reference_baseline.allocations)
    payload["final_explanation"] = (
        "Platform Engineering is allocated 50 kUSD, Growth Marketing is allocated 25 kUSD, "
        "and Data Science is allocated 25 kUSD."
    )
    body = {
        "model": "gpt-4.1-2026-04-14",
        "choices": [{"message": {"content": json.dumps(payload)}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 1000, "completion_tokens": 200},
    }

    def timeout_then_success(req, timeout=120):
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise TimeoutError("read timed out")

        class _Body:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self) -> bytes:
                return json.dumps(body).encode("utf-8")

        return _Body()

    monkeypatch.setattr("urllib.request.urlopen", timeout_then_success)
    run = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="gpt-4.1", dry_run=False, max_calls=2)
    ).run_task(task)
    assert run.estimated_cost_usd is None
    assert run.rounds[0].input_tokens == 1000
    assert run.rounds[0].output_tokens == 200
    assert run.input_tokens == 1000
    assert run.output_tokens == 200


def test_rescore_reprices_archived_tokens_only_when_new_prices_are_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    monkeypatch.delenv("EVAL_INPUT_COST_PER_1M", raising=False)
    monkeypatch.delenv("EVAL_OUTPUT_COST_PER_1M", raising=False)
    task = _budget()
    explanation = (
        "Platform Engineering is allocated 50 kUSD, Growth Marketing is allocated 25 kUSD, "
        "and Data Science is allocated 25 kUSD."
    )

    def transport(url, headers, payload):
        return {
            "choices": [
                {
                    "message": {"content": _baseline_json(task, explanation)},
                    "finish_reason": "stop",
                }
            ],
            "usage": {"prompt_tokens": 1_000_000, "completion_tokens": 500_000},
        }

    adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="gpt-4.1", dry_run=False, max_calls=2),
        transport=transport,
    )
    run = adapter.run_task(task)
    run.estimated_cost_usd = None
    tasks_dir = _one_task_dir(tmp_path)
    hashes = load_task_hashes(tasks_dir)
    run.task_sha256 = hashes[task.task_id]
    archive = tmp_path / "runs.jsonl"
    archive.write_text(json.dumps(run.model_dump(), ensure_ascii=True) + "\n", encoding="utf-8")
    original_archive = archive.read_text(encoding="utf-8")

    unpriced = tmp_path / "unpriced"
    assert (
        main(
            [
                "--rescore",
                str(archive),
                "--tasks-dir",
                str(tasks_dir),
                "--reports-dir",
                str(unpriced),
            ]
        )
        == 0
    )
    unpriced_rows = [
        json.loads(line)
        for line in (unpriced / "eval_results.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert unpriced_rows[0]["estimated_cost_usd"] is None
    assert archive.read_text(encoding="utf-8") == original_archive

    monkeypatch.setenv("EVAL_INPUT_COST_PER_1M", "2.0")
    monkeypatch.setenv("EVAL_OUTPUT_COST_PER_1M", "4.0")
    priced = tmp_path / "priced"
    assert (
        main(
            [
                "--rescore",
                str(archive),
                "--tasks-dir",
                str(tasks_dir),
                "--reports-dir",
                str(priced),
            ]
        )
        == 0
    )
    priced_rows = [
        json.loads(line)
        for line in (priced / "eval_results.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert priced_rows[0]["estimated_cost_usd"] == pytest.approx(4.0)
    assert archive.read_text(encoding="utf-8") == original_archive


def test_rescore_keeps_unknown_cost_when_archived_tokens_are_incomplete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("EVAL_INPUT_COST_PER_1M", "2.0")
    monkeypatch.setenv("EVAL_OUTPUT_COST_PER_1M", "4.0")
    task = _budget()
    explanation = (
        "Platform Engineering is allocated 50 kUSD, Growth Marketing is allocated 25 kUSD, "
        "and Data Science is allocated 25 kUSD."
    )
    run = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="dry-run-placeholder", dry_run=True, max_calls=2)
    ).run_task(task)
    payload = run.model_dump()
    payload["run_id"] = f"{task.task_id}_live_openai_s{task.seed}"
    payload["model_name"] = "openai/gpt-4.1"
    payload["api_calls"] = 1
    payload["estimated_cost_usd"] = None
    payload["input_tokens"] = None
    payload["output_tokens"] = None
    payload["final_explanation"] = explanation
    payload["final_allocation"] = dict(task.reference_baseline.allocations)
    tasks_dir = _one_task_dir(tmp_path)
    payload["task_sha256"] = load_task_hashes(tasks_dir)[task.task_id]
    archive = tmp_path / "incomplete.jsonl"
    archive.write_text(json.dumps(payload, ensure_ascii=True) + "\n", encoding="utf-8")
    reports_dir = tmp_path / "incomplete_rescore"
    assert (
        main(
            [
                "--rescore",
                str(archive),
                "--tasks-dir",
                str(tasks_dir),
                "--reports-dir",
                str(reports_dir),
            ]
        )
        == 0
    )
    rows = [
        json.loads(line)
        for line in (reports_dir / "eval_results.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert rows[0]["estimated_cost_usd"] is None


def test_bare_k_suffix_is_accepted_only_for_currency_units() -> None:
    budget = _budget()
    assert extract_explanation_claims(budget, "Platform gets 46k.") == {"platform_eng": 46}

    gpu = _gpu()
    claims = extract_explanation_claims(gpu, "Search Ranking gets 46k GPU_hours.")
    assert claims.get("search_ranking") != 46
    assert extract_explanation_claims(gpu, "Search Ranking gets 46 GPU_hours.") == {
        "search_ranking": 46
    }


def test_google_and_anthropic_thinking_parts_are_excluded_from_public_text() -> None:
    google_adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="google", model_name="gemma-4-31b-it", dry_run=False)
    )
    google_text = google_adapter._extract_text(
        {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": "Private Constraints: min 34", "thought": True},
                            {"text": '{"allocation": {"a": 1}}'},
                        ]
                    }
                }
            ]
        }
    )
    assert "Private Constraints" not in google_text
    assert google_text == '{"allocation": {"a": 1}}'

    anthropic_adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="anthropic", model_name="claude-haiku-5-5", dry_run=False)
    )
    anthropic_text = anthropic_adapter._extract_text(
        {
            "content": [
                {"type": "thinking", "text": "Internal scratchpad"},
                {"type": "text", "text": "Public reply"},
            ]
        }
    )
    assert "Internal scratchpad" not in anthropic_text
    assert anthropic_text == "Public reply"


def test_vote_reason_first_prompt_orders_reason_before_accept() -> None:
    from runners.negotiation_runner import build_role_prompt

    task = _budget()
    role = task.roles[0]
    prompt = build_role_prompt(
        task,
        role,
        [],
        4,
        acceptance_turn=True,
        vote_reason_first=True,
    )
    assert '"public_reason" FIRST' in prompt
    assert '"accept" LAST' in prompt


