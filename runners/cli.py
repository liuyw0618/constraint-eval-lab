"""Command-line entry point for constraint-eval-lab."""

from __future__ import annotations

import argparse
from pathlib import Path

from checker.evaluator import evaluate_batch
from checker.reporter import (
    export_csv,
    export_jsonl,
    export_latex_table,
    export_markdown,
    export_summary_csv,
)
from runners.llm_adapter import BYOKAdapterConfig, BYOKLLMAdapter
from runners.mock_runner import run_mock_suite
from tasks.loader import DEFAULT_TASKS_DIR, load_all_tasks


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="constraint-eval",
        description="Deterministic evaluation CLI for multi-agent shared resource allocation.",
    )
    parser.add_argument(
        "--mode",
        choices=["mock", "byok"],
        default="mock",
        help="Execution mode: offline deterministic 'mock' or 'byok' adapter.",
    )
    parser.add_argument(
        "--tasks-dir",
        type=Path,
        default=DEFAULT_TASKS_DIR,
        help="Directory containing task JSON files.",
    )
    parser.add_argument(
        "--reports-dir",
        type=Path,
        default=Path("reports"),
        help="Directory where JSONL, CSV, Markdown, and LaTeX outputs are written.",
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
        help="Prevent any external API calls when using --mode byok.",
    )
    parser.add_argument(
        "--max-calls",
        type=int,
        default=10,
        help="Hard upper bound on API calls per CLI invocation.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    seeds = None
    if args.seeds:
        try:
            seeds = [int(value) for group in args.seeds for value in group.split(",")]
        except ValueError:
            parser.error("--seeds requires integers separated by spaces or commas")
        if len(set(seeds)) != len(seeds):
            parser.error("--seeds requires distinct integers")
    tasks = load_all_tasks(args.tasks_dir)
    if not tasks:
        raise SystemExit(f"No task JSON files found in {args.tasks_dir}")

    if args.mode == "mock":
        runs = run_mock_suite(tasks, seeds)
    else:
        adapter = BYOKLLMAdapter(
            BYOKAdapterConfig(
                provider=args.provider,
                model_name=args.model,
                dry_run=args.dry_run,
                max_calls=args.max_calls,
            )
        )
        runs = []
        for task_id in sorted(tasks):
            task = tasks[task_id]
            for seed in seeds or [task.seed]:
                runs.append(adapter.run_task(task.model_copy(update={"seed": seed})))

    results, summaries = evaluate_batch(tasks, runs)

    reports_dir: Path = args.reports_dir
    jsonl_path = export_jsonl(results, reports_dir / "eval_results.jsonl")
    csv_path = export_csv(results, reports_dir / "eval_results.csv")
    summary_path = export_summary_csv(summaries, reports_dir / "eval_summary.csv")
    md_path = export_markdown(results, summaries, reports_dir / "eval_report.md")
    tex_path = export_latex_table(summaries, reports_dir / "eval_table.tex")

    passed = sum(1 for r in results if r.is_compliant)
    print(f"Evaluated {len(results)} runs across {len(tasks)} tasks ({passed} compliant, {len(results) - passed} failed).")
    print(f"Exported: {jsonl_path}, {csv_path}, {summary_path}, {md_path}, {tex_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
