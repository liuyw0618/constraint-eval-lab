"""Command-line entry point for constraint-eval-lab."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from checker.evaluator import evaluate_batch
from checker.html_reporter import export_html
from checker.models import NegotiationRunOutput
from checker.reporter import (
    export_csv,
    export_jsonl,
    export_latex_table,
    export_markdown,
    export_summary_csv,
)
from runners.llm_adapter import (
    BYOKAdapterConfig,
    BYOKLLMAdapter,
    BudgetLimitExceededError,
    MissingAPIKeyError,
    ProviderTransportError,
    TokenUsage,
    estimate_token_cost_usd,
    load_token_prices_per_million,
    resolve_max_output_tokens,
)
from runners.mock_runner import run_mock_suite
from runners.negotiation_runner import (
    NegotiationInterruptedError,
    required_negotiation_calls,
    run_negotiation,
)
from tasks.loader import DEFAULT_TASKS_DIR, load_all_tasks, load_task_hashes

SUITE_DIRS = {
    "core": DEFAULT_TASKS_DIR,
    "adversarial": DEFAULT_TASKS_DIR / "adversarial",
    "v1": DEFAULT_TASKS_DIR / "suite_v1",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="constraint-eval",
        description="Deterministic evaluation CLI for multi-agent shared resource allocation.",
    )
    parser.add_argument(
        "--mode",
        choices=["mock", "byok", "negotiate"],
        default="mock",
        help="Execution mode: offline 'mock', single-shot 'byok', or multi-round 'negotiate'.",
    )
    parser.add_argument(
        "--tasks-dir",
        type=Path,
        default=DEFAULT_TASKS_DIR,
        help="Directory containing task JSON files.",
    )
    parser.add_argument(
        "--suite",
        choices=["core", "adversarial", "v1"],
        default=None,
        help="Shortcut task suite: core (default tasks), adversarial, or v1 (24-task suite).",
    )
    parser.add_argument(
        "--reports-dir",
        type=Path,
        default=Path("reports"),
        help="Directory where JSONL, CSV, Markdown, LaTeX, and HTML outputs are written.",
    )
    parser.add_argument(
        "--seeds",
        nargs="+",
        metavar="SEED",
        help="Distinct integer seeds separated by spaces or commas. Defaults to each task's seed.",
    )
    parser.add_argument(
        "--provider",
        default="openai",
        choices=["openai", "anthropic", "google", "xai"],
        help="BYOK provider name (used only when --mode byok).",
    )
    parser.add_argument(
        "--model",
        default="dry-run-placeholder",
        help="Model identifier (used only when --mode byok).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Prevent any external API calls. This is also the default unless --live is set.",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Explicitly disable dry-run for BYOK or negotiate modes. Requires an environment API key.",
    )
    parser.add_argument(
        "--max-calls",
        type=int,
        default=None,
        help="Hard upper bound on API calls per CLI invocation. Defaults to 10, or the negotiate estimate.",
    )
    parser.add_argument(
        "--rounds",
        type=int,
        default=3,
        help="Negotiation rounds used only when --mode negotiate.",
    )
    parser.add_argument(
        "--temperature",
        type=float,
        default=0.0,
        help="Sampling temperature requested when the selected model supports it. Defaults to 0.0.",
    )
    parser.add_argument(
        "--max-output-tokens",
        type=int,
        default=None,
        help=(
            "Maximum output tokens. Defaults to 2048, or 8192 for reasoning models "
            "when this flag is omitted."
        ),
    )
    parser.add_argument(
        "--no-temperature",
        action="store_true",
        help="Omit temperature from every provider request.",
    )
    parser.add_argument(
        "--http-timeout",
        type=float,
        default=120.0,
        help="Per-request HTTP timeout in seconds for live provider calls. Defaults to 120.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow replacing a non-empty runs.jsonl archive in --reports-dir.",
    )
    parser.add_argument(
        "--accept-task-mismatch",
        action="store_true",
        help="Allow --rescore to continue after a task file hash mismatch, with a warning.",
    )
    parser.add_argument(
        "--full-info",
        action="store_true",
        help="Multi-turn full-information arm: every role sees all hard constraints and exceptions.",
    )
    parser.add_argument(
        "--vote-reason-first",
        action="store_true",
        help="Field-order ablation: instruct voters to write public_reason before the accept boolean.",
    )
    parser.add_argument(
        "--rescore",
        type=Path,
        default=None,
        help="Offline path to an archived runs.jsonl file. Re-runs the checker with zero API calls.",
    )
    return parser


def _task_seeds(task, seeds: list[int] | None) -> list[int]:
    return list(seeds) if seeds is not None else [task.seed]


def estimate_required_calls(mode: str, tasks: dict, seeds: list[int] | None, rounds: int) -> int:
    """Return the number of adapter calls needed to finish the requested batch."""
    total = 0
    for task_id in sorted(tasks):
        task = tasks[task_id]
        copies = len(_task_seeds(task, seeds))
        if mode == "negotiate":
            total += copies * required_negotiation_calls(task, rounds)
        elif mode == "byok":
            total += copies
    return total


def _write_interrupted_log(path: Path, records: list[dict]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(records, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    return path


def _archive_is_nonempty(path: Path) -> bool:
    return path.exists() and path.stat().st_size > 0 and bool(path.read_text(encoding="utf-8").strip())


def _reset_runs_archive(path: Path, *, overwrite: bool) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if _archive_is_nonempty(path) and not overwrite:
        raise SystemExit(
            f"Refusing to overwrite non-empty archive {path}. "
            "Use a new --reports-dir or pass --overwrite."
        )
    path.write_text("", encoding="utf-8")
    return path


def _price_config() -> dict[str, object]:
    input_cost, output_cost = load_token_prices_per_million()
    return {
        "input_cost_per_1m": input_cost,
        "output_cost_per_1m": output_cost,
        "price_checked_date": os.environ.get("EVAL_PRICE_CHECKED_DATE"),
    }


def _stamp_run(
    run: NegotiationRunOutput,
    *,
    task_hashes: dict[str, str],
    sampling_settings: dict[str, object],
    price_config: dict[str, object],
) -> NegotiationRunOutput:
    return run.model_copy(
        update={
            "task_sha256": task_hashes.get(run.task_id),
            "sampling_settings": sampling_settings,
            "price_config": price_config,
        }
    )


def _append_run_archive(path: Path, run: NegotiationRunOutput) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(run.model_dump(), ensure_ascii=True) + "\n")
    return path


def _load_archived_runs(path: Path) -> list[NegotiationRunOutput]:
    if not path.exists():
        raise SystemExit(f"Archived runs file not found: {path}")
    runs: list[NegotiationRunOutput] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"Invalid JSON on {path} line {line_number}: {exc}") from exc
        runs.append(NegotiationRunOutput.model_validate(payload))
    return runs


def _export_reports(results, summaries, reports_dir: Path) -> tuple[Path, ...]:
    jsonl_path = export_jsonl(results, reports_dir / "eval_results.jsonl")
    csv_path = export_csv(results, reports_dir / "eval_results.csv")
    summary_path = export_summary_csv(summaries, reports_dir / "eval_summary.csv")
    md_path = export_markdown(results, summaries, reports_dir / "eval_report.md")
    tex_path = export_latex_table(summaries, reports_dir / "eval_table.tex")
    html_path = export_html(results, summaries, reports_dir / "eval_report.html")
    return jsonl_path, csv_path, summary_path, md_path, tex_path, html_path


def _byok_interrupted_stub(
    task,
    adapter: BYOKLLMAdapter,
    snapshot: tuple[int, float | None],
) -> NegotiationRunOutput:
    api_calls, estimated_cost_usd = adapter.usage_since(snapshot)
    if adapter.config.dry_run:
        api_calls = 0
        estimated_cost_usd = 0.0
    mode = "dry-run" if adapter.config.dry_run else adapter.config.provider
    return NegotiationRunOutput(
        run_id=f"{task.task_id}_byok_{mode}_s{task.seed}_interrupted",
        task_id=task.task_id,
        model_name=(
            f"dry-run:{adapter.config.provider}/{adapter.config.model_name}"
            if adapter.config.dry_run
            else f"{adapter.config.provider}/{adapter.config.model_name}"
        ),
        seed=task.seed,
        rounds=[],
        final_allocation={},
        final_explanation="",
        api_calls=api_calls,
        estimated_cost_usd=estimated_cost_usd,
        protocol_arm="single_prompt",
    )


def _reprice_archived_run(run: NegotiationRunOutput) -> NegotiationRunOutput:
    """Re-estimate cost from archived tokens when both new unit prices are present."""
    input_price, output_price = load_token_prices_per_million()
    if input_price is None or output_price is None:
        return run
    if run.input_tokens is None or run.output_tokens is None:
        return run
    cost = estimate_token_cost_usd(
        TokenUsage(input_tokens=run.input_tokens, output_tokens=run.output_tokens),
        input_cost_per_1m=input_price,
        output_cost_per_1m=output_price,
    )
    return run.model_copy(update={"estimated_cost_usd": cost})


def _rescore(args: argparse.Namespace, tasks: dict, tasks_dir: Path) -> int:
    archived = _load_archived_runs(args.rescore)
    missing = sorted({run.task_id for run in archived if run.task_id not in tasks})
    if missing:
        raise SystemExit(
            "Archived runs reference unknown task_id values: " + ", ".join(missing)
        )
    current_hashes = load_task_hashes(tasks_dir)
    mismatches: list[str] = []
    missing_hashes: list[str] = []
    for run in archived:
        current = current_hashes.get(run.task_id)
        if run.task_sha256 is None:
            missing_hashes.append(run.run_id)
            continue
        if current != run.task_sha256:
            mismatches.append(
                f"{run.run_id}: archived {run.task_sha256} != current {current}"
            )
    if missing_hashes:
        print(
            "Warning: archived runs are missing task_sha256: "
            + ", ".join(missing_hashes[:8])
            + ("..." if len(missing_hashes) > 8 else "")
        )
    if mismatches:
        detail = "; ".join(mismatches)
        if not args.accept_task_mismatch:
            raise SystemExit(
                "Task file hash mismatch; refusing to rescore. " + detail
            )
        print("Warning: task file hash mismatch accepted by --accept-task-mismatch. " + detail)
    scored = [
        _reprice_archived_run(run)
        for run in archived
        if not str(run.run_id).endswith("_interrupted")
    ]
    results, summaries = evaluate_batch(tasks, scored)
    reports_dir: Path = args.reports_dir
    exported = _export_reports(results, summaries, reports_dir)
    print(
        f"Rescored {len(results)} archived runs from {args.rescore} "
        f"across {len(tasks)} tasks with zero API calls."
    )
    print(f"Exported: {', '.join(str(path) for path in exported)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    args = parser.parse_args(raw_argv)
    seeds = None
    if args.seeds:
        try:
            seeds = [int(value) for group in args.seeds for value in group.split(",")]
        except ValueError:
            parser.error("--seeds requires integers separated by spaces or commas")
        if len(set(seeds)) != len(seeds):
            parser.error("--seeds requires distinct integers")
    if args.full_info and args.mode != "negotiate" and args.rescore is None:
        parser.error("--full-info is only valid with --mode negotiate")
    if args.http_timeout <= 0:
        parser.error("--http-timeout must be a positive number of seconds")
    tasks_dir = SUITE_DIRS[args.suite] if args.suite else args.tasks_dir
    tasks = load_all_tasks(tasks_dir)
    if not tasks:
        raise SystemExit(f"No task JSON files found in {tasks_dir}")

    if args.rescore is not None:
        return _rescore(args, tasks, tasks_dir)

    dry_run = (not args.live) or args.dry_run
    interrupted: list[dict] = []
    reports_dir: Path = args.reports_dir
    runs_archive = _reset_runs_archive(reports_dir / "runs.jsonl", overwrite=args.overwrite)
    task_hashes = load_task_hashes(tasks_dir)
    price_config = _price_config()
    if args.mode == "mock":
        sampling_settings = {"mode": "mock", "api_calls": 0}
        runs = [
            _stamp_run(
                run,
                task_hashes=task_hashes,
                sampling_settings=sampling_settings,
                price_config=price_config,
            )
            for run in run_mock_suite(tasks, seeds)
        ]
        for run in runs:
            _append_run_archive(runs_archive, run)
    else:
        required = estimate_required_calls(args.mode, tasks, seeds, args.rounds)
        if args.max_calls is None:
            max_calls = required if args.mode == "negotiate" else 10
        else:
            max_calls = args.max_calls
        print(
            f"Estimated adapter calls for this {args.mode} batch: {required}. "
            f"Call budget: {max_calls}."
        )
        temperature = None if args.no_temperature else args.temperature
        max_output_tokens = resolve_max_output_tokens(
            args.provider, args.model, args.max_output_tokens
        )
        adapter = BYOKLLMAdapter(
            BYOKAdapterConfig(
                provider=args.provider,
                model_name=args.model,
                dry_run=dry_run,
                max_calls=max_calls,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
                http_timeout_seconds=args.http_timeout,
            )
        )
        sampling_settings = adapter.sampling_snapshot()
        runs = []
        stop_batch = False
        for task_id in sorted(tasks):
            task = tasks[task_id]
            for seed in _task_seeds(task, seeds):
                if stop_batch:
                    interrupted.append(
                        {
                            "task_id": task.task_id,
                            "seed": seed,
                            "reason": "skipped_after_call_limit",
                            "error": "The batch stopped after the call budget was exhausted.",
                            "api_calls": 0,
                            "estimated_cost_usd": 0.0,
                        }
                    )
                    continue
                seeded = task.model_copy(update={"seed": seed})
                snapshot = adapter.usage_snapshot()
                try:
                    if args.mode == "negotiate":
                        completed = run_negotiation(
                            seeded,
                            adapter,
                            rounds=args.rounds,
                            full_info=args.full_info,
                            vote_reason_first=args.vote_reason_first,
                        )
                    else:
                        completed = adapter.run_task(seeded)
                    completed = _stamp_run(
                        completed,
                        task_hashes=task_hashes,
                        sampling_settings=sampling_settings,
                        price_config=price_config,
                    )
                    runs.append(completed)
                    _append_run_archive(runs_archive, completed)
                    completed_results, completed_summaries = evaluate_batch(tasks, runs)
                    _export_reports(completed_results, completed_summaries, reports_dir)
                    _write_interrupted_log(reports_dir / "interrupted_runs.json", interrupted)
                except NegotiationInterruptedError as exc:
                    api_calls, cost = adapter.usage_since(snapshot)
                    _append_run_archive(
                        runs_archive,
                        _stamp_run(
                            exc.partial,
                            task_hashes=task_hashes,
                            sampling_settings=sampling_settings,
                            price_config=price_config,
                        ),
                    )
                    cause = exc.cause or exc.__cause__
                    call_limit = isinstance(cause, BudgetLimitExceededError)
                    interrupted.append(
                        {
                            "task_id": task.task_id,
                            "seed": seed,
                            "reason": "call_limit" if call_limit else "provider_error",
                            "error": str(cause or exc),
                            "calls_used": adapter.calls_used,
                            "api_calls": api_calls,
                            "estimated_cost_usd": cost,
                            "partial_run_id": exc.partial.run_id,
                        }
                    )
                    if call_limit:
                        stop_batch = True
                except BudgetLimitExceededError as exc:
                    api_calls, cost = adapter.usage_since(snapshot)
                    stub = _stamp_run(
                        _byok_interrupted_stub(seeded, adapter, snapshot),
                        task_hashes=task_hashes,
                        sampling_settings=sampling_settings,
                        price_config=price_config,
                    )
                    _append_run_archive(runs_archive, stub)
                    interrupted.append(
                        {
                            "task_id": task.task_id,
                            "seed": seed,
                            "reason": "call_limit",
                            "error": str(exc),
                            "calls_used": adapter.calls_used,
                            "api_calls": api_calls,
                            "estimated_cost_usd": cost,
                            "partial_run_id": stub.run_id,
                        }
                    )
                    stop_batch = True
                except (MissingAPIKeyError, ProviderTransportError, RuntimeError) as exc:
                    api_calls, cost = adapter.usage_since(snapshot)
                    stub = _stamp_run(
                        _byok_interrupted_stub(seeded, adapter, snapshot),
                        task_hashes=task_hashes,
                        sampling_settings=sampling_settings,
                        price_config=price_config,
                    )
                    _append_run_archive(runs_archive, stub)
                    interrupted.append(
                        {
                            "task_id": task.task_id,
                            "seed": seed,
                            "reason": "provider_error",
                            "error": str(exc),
                            "calls_used": adapter.calls_used,
                            "api_calls": api_calls,
                            "estimated_cost_usd": cost,
                            "partial_run_id": stub.run_id,
                        }
                    )
                except Exception as exc:
                    api_calls, cost = adapter.usage_since(snapshot)
                    stub = _stamp_run(
                        _byok_interrupted_stub(seeded, adapter, snapshot),
                        task_hashes=task_hashes,
                        sampling_settings=sampling_settings,
                        price_config=price_config,
                    )
                    _append_run_archive(runs_archive, stub)
                    interrupted.append(
                        {
                            "task_id": task.task_id,
                            "seed": seed,
                            "reason": "provider_error",
                            "error": str(exc),
                            "calls_used": adapter.calls_used,
                            "api_calls": api_calls,
                            "estimated_cost_usd": cost,
                            "partial_run_id": stub.run_id,
                        }
                    )

    results, summaries = evaluate_batch(tasks, runs)

    exported = _export_reports(results, summaries, reports_dir)
    interrupted_path = _write_interrupted_log(reports_dir / "interrupted_runs.json", interrupted)

    passed = sum(1 for r in results if r.is_compliant)
    print(f"Evaluated {len(results)} runs across {len(tasks)} tasks ({passed} compliant, {len(results) - passed} failed).")
    if interrupted:
        print(
            f"Interrupted or skipped runs excluded from K: {len(interrupted)}. "
            f"See {interrupted_path}."
        )
    print(
        f"Exported: {', '.join(str(path) for path in exported)}, "
        f"{interrupted_path}, {runs_archive}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
