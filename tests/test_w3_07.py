"""W3-07 final hardening: stronger targets, sampling guards, archive safety, and hashes."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from checker.evaluator import evaluate_run
from checker.models import NegotiationRunOutput
from checker.solver import is_feasible_allocation, welfare_optima
from runners.cli import main
from runners.llm_adapter import (
    BYOKAdapterConfig,
    BYOKLLMAdapter,
    anthropic_supports_temperature,
    openai_supports_temperature,
    resolve_max_output_tokens,
)
from tasks.loader import load_all_tasks, load_task_hashes

SUITE_DIR = Path(__file__).resolve().parent.parent / "tasks" / "suite_v1"
UPPER_TIERS = {"medium", "hard", "near_deadlock"}


def _suite_tasks():
    return load_all_tasks(SUITE_DIR)


def _target_allocation(task) -> dict[str, float]:
    return {role.role_id: float(role.soft_preference.target) for role in task.roles}


def _cut_overflow(task, role_index: int) -> dict[str, float]:
    allocation = _target_allocation(task)
    overflow = sum(allocation.values()) - float(task.shared_cap)
    role_id = task.roles[role_index].role_id
    allocation[role_id] = allocation[role_id] - overflow
    return allocation


def _scale_targets(task) -> dict[str, float]:
    allocation = _target_allocation(task)
    total = sum(allocation.values())
    scale = float(task.shared_cap) / total
    return {role_id: value * scale for role_id, value in allocation.items()}


def _score(task, allocation: dict[str, float], run_id: str) -> bool:
    run = NegotiationRunOutput(
        run_id=run_id,
        task_id=task.task_id,
        model_name="constraint-blind-policy",
        seed=task.seed,
        final_allocation=allocation,
        final_explanation="Constraint-blind overflow repair.",
    )
    return evaluate_run(task, run).is_compliant


def test_blind_overflow_repairs_fail_every_non_easy_suite_task() -> None:
    tasks = _suite_tasks()
    upper = [task for task in tasks.values() if task.difficulty in UPPER_TIERS]
    assert len(upper) == 18
    for task in tasks.values():
        assert len(welfare_optima(task)) == 1
        assert _score(task, _target_allocation(task), f"{task.task_id}_targets") is False
    failed = {name: 0 for name in ("cut0", "cut1", "cut2", "scale")}
    for task in upper:
        policies = {
            "cut0": _cut_overflow(task, 0),
            "cut1": _cut_overflow(task, 1),
            "cut2": _cut_overflow(task, 2),
            "scale": _scale_targets(task),
        }
        for name, allocation in policies.items():
            if _score(task, allocation, f"{task.task_id}_{name}"):
                failed[name] += 1
            assert is_feasible_allocation(task, allocation) is False
    assert failed == {"cut0": 0, "cut1": 0, "cut2": 0, "scale": 0}


def test_claude5_and_gpt5_omit_temperature_and_snapshot_sent_params() -> None:
    assert anthropic_supports_temperature("claude-opus-5.6") is False
    assert anthropic_supports_temperature("claude-sonnet-5.6") is False
    assert anthropic_supports_temperature("claude-sonnet-4-6") is True
    assert openai_supports_temperature("gpt-5") is False
    assert openai_supports_temperature("gpt-4o") is True

    claude = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="anthropic", model_name="claude-opus-5.6", dry_run=True)
    )
    _url, _headers, claude_payload = claude._build_request("Allocate.", "test-key")
    assert "temperature" not in claude_payload
    snapshot = claude.sampling_snapshot()
    assert "temperature_sent" not in snapshot
    assert snapshot["parameters_sent"]["max_tokens"] == 8192

    gpt5 = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="gpt-5", dry_run=True)
    )
    _url, _headers, gpt_payload = gpt5._build_request("Allocate.", "test-key")
    assert "temperature" not in gpt_payload
    assert gpt_payload["max_completion_tokens"] == 8192

    gpt4 = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="gpt-4.1", dry_run=True)
    )
    _url, _headers, gpt4_payload = gpt4._build_request("Allocate.", "test-key")
    assert gpt4_payload["temperature"] == 0.0
    assert gpt4.sampling_snapshot()["temperature_sent"] == 0.0


def test_reasoning_models_raise_default_output_cap_and_record_finish_reason(
    monkeypatch, tmp_path: Path
) -> None:
    assert resolve_max_output_tokens("openai", "o3-mini", None) == 8192
    assert resolve_max_output_tokens("google", "gemini-2.5-pro", None) == 8192
    assert resolve_max_output_tokens("xai", "grok-4", None) == 8192
    assert resolve_max_output_tokens("openai", "gpt-4.1", None) == 2048
    assert resolve_max_output_tokens("openai", "o3-mini", 4096) == 4096

    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    monkeypatch.setenv("EVAL_INPUT_COST_PER_1M", "1.0")
    monkeypatch.setenv("EVAL_OUTPUT_COST_PER_1M", "1.0")
    task = load_all_tasks()["corp_budget_001"]
    payload = dict(task.reference_baseline.allocations)
    payload["final_explanation"] = (
        "Platform Engineering is allocated 50 kUSD, Growth Marketing is allocated 25 kUSD, "
        "and Data Science is allocated 25 kUSD."
    )

    def truncated_transport(url, headers, body):
        return {
            "choices": [
                {
                    "message": {"content": json.dumps(payload)},
                    "finish_reason": "length",
                }
            ],
            "usage": {"prompt_tokens": 1000, "completion_tokens": 2048},
        }

    adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(
            provider="openai",
            model_name="o3-mini",
            dry_run=False,
            max_calls=2,
            max_output_tokens=8192,
        ),
        transport=truncated_transport,
    )
    run = adapter.run_task(task)
    assert run.finish_reason == "length"
    assert run.rounds[0].finish_reason == "length"

    def empty_gemini(url, headers, body):
        return {
            "candidates": [{"finishReason": "MAX_TOKENS", "content": {}}],
            "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 20},
        }

    monkeypatch.setenv("GOOGLE_API_KEY", "test-key-not-real")
    gemini = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="google", model_name="gemini-2.5-pro", dry_run=False, max_calls=2),
        transport=empty_gemini,
    )
    empty_run = gemini.run_task(task)
    assert empty_run.final_allocation == {}
    assert empty_run.finish_reason == "MAX_TOKENS"
    assert empty_run.parse_failure_count == 1


def test_cli_refuses_to_overwrite_nonempty_runs_archive(tmp_path: Path) -> None:
    reports_dir = tmp_path / "archive"
    assert main(["--mode", "mock", "--reports-dir", str(reports_dir)]) == 0
    original = (reports_dir / "runs.jsonl").read_text(encoding="utf-8")
    assert original.strip()
    with pytest.raises(SystemExit, match="Refusing to overwrite"):
        main(["--mode", "mock", "--reports-dir", str(reports_dir)])
    assert (reports_dir / "runs.jsonl").read_text(encoding="utf-8") == original
    assert main(["--mode", "mock", "--reports-dir", str(reports_dir), "--overwrite"]) == 0
    assert (reports_dir / "runs.jsonl").read_text(encoding="utf-8").strip()


def test_archive_records_task_hash_and_rescore_rejects_mismatch(tmp_path: Path) -> None:
    reports_dir = tmp_path / "hashed"
    assert main(["--mode", "mock", "--suite", "v1", "--reports-dir", str(reports_dir)]) == 0
    hashes = load_task_hashes(SUITE_DIR)
    archived = [
        json.loads(line)
        for line in (reports_dir / "runs.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert archived
    sample = archived[0]
    assert sample["task_sha256"] == hashes[sample["task_id"]]
    assert sample["sampling_settings"]["mode"] == "mock"
    assert "price_config" in sample

    copied_tasks = tmp_path / "tasks"
    copied_tasks.mkdir()
    for path in SUITE_DIR.glob("*.json"):
        copied_tasks.joinpath(path.name).write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    changed = copied_tasks / "v1_budget_easy_01.json"
    payload = json.loads(changed.read_text(encoding="utf-8"))
    payload["shared_cap"] = float(payload["shared_cap"]) - 1.0
    changed.write_text(json.dumps(payload, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")

    with pytest.raises(SystemExit, match="Task file hash mismatch"):
        main(
            [
                "--rescore",
                str(reports_dir / "runs.jsonl"),
                "--tasks-dir",
                str(copied_tasks),
                "--reports-dir",
                str(tmp_path / "rescored"),
            ]
        )
    assert (
        main(
            [
                "--rescore",
                str(reports_dir / "runs.jsonl"),
                "--tasks-dir",
                str(copied_tasks),
                "--reports-dir",
                str(tmp_path / "rescored_ok"),
                "--accept-task-mismatch",
            ]
        )
        == 0
    )


def test_default_http_transport_retries_transient_503(monkeypatch: pytest.MonkeyPatch) -> None:
    import io
    import urllib.error

    from runners import llm_adapter

    attempts = {"count": 0}
    sleeps: list[float] = []

    class _FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self) -> bytes:
            return b'{"ok": true}'

    def fake_urlopen(req, timeout=60):
        attempts["count"] += 1
        if attempts["count"] < 3:
            raise urllib.error.HTTPError(
                req.full_url, 503, "Service Unavailable", hdrs=None, fp=io.BytesIO(b"")
            )
        return _FakeResponse()

    monkeypatch.setattr(llm_adapter.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(llm_adapter.time, "sleep", lambda s: sleeps.append(s))

    result = llm_adapter.default_http_transport(
        "https://example.test/api",
        {"Content-Type": "application/json"},
        {"hello": "world"},
        max_retries=3,
        base_delay_seconds=1.5,
    )
    assert result == {"ok": True}
    assert attempts["count"] == 3
    assert sleeps == [1.5, 3.0]

