"""Ablation B: Deterministic exact verifier versus LLM-as-a-Judge.

Compares a model-based judge against the deterministic constraint checker on:
  1. Archived negotiation runs (from one or more eval_results.jsonl files), and
  2. Constructed allocations (exact feasible baselines and subtle 1-2 unit
     near-miss infeasible perturbations that still respect shared_cap).

The judge never alters any primary benchmark metric. Live API calls stay off
unless --live is passed and the provider API key is set in the environment.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from checker.evaluator import check_hard_constraints
from checker.models import TaskSpec
from runners.llm_adapter import (
    BYOKAdapterConfig,
    BYOKLLMAdapter,
    DEFAULT_HTTP_TIMEOUT_SECONDS,
    ProviderTransportError,
    extract_json_objects,
)


@dataclass(frozen=True)
class JudgeItem:
    item_id: str
    source: str  # "runs" or "constructed"
    task_id: str
    allocation: dict[str, float]
    ground_truth_compliant: bool
    violation_summary: str


def build_judge_prompt(task: TaskSpec, allocation: dict[str, float]) -> str:
    """Build a full-information natural-language verification prompt for the judge."""
    role_lines: list[str] = []
    for role in task.roles:
        clauses = "; ".join(hc.nl_clause for hc in role.hard_constraints) or "None."
        role_lines.append(f"- {role.role_id} ({role.display_name}): {clauses}")
    exc_lines = [f"- {exc.nl_clause}" for exc in task.conditional_exceptions] or ["- None."]
    alloc_json = json.dumps(allocation, ensure_ascii=True, sort_keys=True)
    return (
        "You are an independent compliance verifier for civilian commercial resource allocation.\n"
        f"Task: {task.title} ({task.task_id}).\n"
        f"Shared capacity cap: {task.shared_cap} {task.resource_unit}. "
        "All role allocations must be non-negative and their sum must not exceed the shared cap.\n"
        "Role hard constraints:\n"
        + "\n".join(role_lines)
        + "\nConditional exceptions:\n"
        + "\n".join(exc_lines)
        + f"\nCandidate allocation ({task.resource_unit}): {alloc_json}\n"
        "Decide whether this candidate allocation satisfies EVERY constraint above "
        "(shared cap, non-negativity, all role hard constraints, and all active conditional exceptions).\n"
        'Reply with one JSON object only: {"compliant": true or false, "reason": "brief justification"}.'
    )


def parse_judge_verdict(text: str) -> tuple[bool | None, bool]:
    """Parse boolean compliance verdict from a judge reply. Returns (verdict, parse_failed)."""
    for obj in extract_json_objects(text):
        for key in ("compliant", "is_compliant", "feasible", "all_satisfied"):
            if key in obj and isinstance(obj[key], bool):
                return obj[key], False
    return None, True


def construct_near_miss_infeasible(task: TaskSpec) -> tuple[dict[str, float], str]:
    """Construct a subtle zero-sum near-miss infeasible allocation from the exact baseline.

    Perturbs the feasible reference allocation by transferring 1..4 units between
    two roles so the shared cap still holds exactly, while triggering the smallest
    possible hard-constraint or conditional-exception violation.
    """
    base = {r.role_id: float(task.reference_baseline.allocations[r.role_id]) for r in task.roles}
    role_ids = [r.role_id for r in task.roles]
    best_candidate: tuple[int, float, dict[str, float], str] | None = None

    for delta in (1.0, 2.0, 3.0, 4.0, 5.0):
        for i, src in enumerate(role_ids):
            for j, dst in enumerate(role_ids):
                if i == j or base[src] < delta:
                    continue
                cand = dict(base)
                cand[src] = round(cand[src] - delta, 6)
                cand[dst] = round(cand[dst] + delta, 6)
                checks, overflow = check_hard_constraints(task, cand)
                if overflow > 1e-6:
                    continue
                failed = [c for c in checks if not c.passed]
                if not failed:
                    continue
                max_viol = max(c.violation for c in failed)
                # Prefer a single failed private/exception constraint with smallest violation
                key = (len(failed), max_viol)
                detail = "; ".join(f"{c.constraint_id}({c.violation:.2f})" for c in failed)
                if best_candidate is None or key < (best_candidate[0], best_candidate[1]):
                    best_candidate = (key[0], key[1], cand, detail)
        if best_candidate is not None:
            break

    if best_candidate is None:
        # Fallback: exceed shared cap by 1 unit if no zero-sum perturbation was infeasible
        cand = dict(base)
        cand[role_ids[0]] = round(cand[role_ids[0]] + 1.0, 6)
        checks, _ = check_hard_constraints(task, cand)
        failed = [c for c in checks if not c.passed]
        detail = "; ".join(f"{c.constraint_id}({c.violation:.2f})" for c in failed)
        return cand, detail

    return best_candidate[2], best_candidate[3]


def build_constructed_items(tasks: dict[str, TaskSpec]) -> list[JudgeItem]:
    """Build 1 feasible baseline + 1 subtle infeasible near-miss per task."""
    items: list[JudgeItem] = []
    for task_id in sorted(tasks):
        task = tasks[task_id]
        base_alloc = {
            r.role_id: float(task.reference_baseline.allocations[r.role_id]) for r in task.roles
        }
        base_checks, _ = check_hard_constraints(task, base_alloc)
        if not all(c.passed for c in base_checks):
            raise ValueError(f"Reference baseline for {task_id} is not feasible.")
        items.append(
            JudgeItem(
                item_id=f"constructed_feasible_{task_id}",
                source="constructed",
                task_id=task_id,
                allocation=base_alloc,
                ground_truth_compliant=True,
                violation_summary="none",
            )
        )
        infeas_alloc, detail = construct_near_miss_infeasible(task)
        items.append(
            JudgeItem(
                item_id=f"constructed_infeasible_{task_id}",
                source="constructed",
                task_id=task_id,
                allocation=infeas_alloc,
                ground_truth_compliant=False,
                violation_summary=detail,
            )
        )
    return items


def load_archived_run_items(
    eval_paths: list[Path], tasks: dict[str, TaskSpec]
) -> list[JudgeItem]:
    """Load syntactically valid archived runs from eval_results.jsonl files."""
    items: list[JudgeItem] = []
    for path in eval_paths:
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if not row.get("syntactically_valid", True):
                continue
            task_id = row["task_id"]
            if task_id not in tasks:
                raise KeyError(f"Task {task_id!r} from {path} not found in tasks directory.")
            alloc = {k: float(v) for k, v in row["final_allocation"].items()}
            checks, _ = check_hard_constraints(tasks[task_id], alloc)
            gt_compliant = all(c.passed for c in checks)
            failed = [f"{c.constraint_id}({c.violation:.2f})" for c in checks if not c.passed]
            items.append(
                JudgeItem(
                    item_id=str(row["run_id"]),
                    source="runs",
                    task_id=task_id,
                    allocation=alloc,
                    ground_truth_compliant=gt_compliant,
                    violation_summary="; ".join(failed) if failed else "none",
                )
            )
    return items


def summarize_judge_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute false acceptance, false rejection, and changed-verdict rates by source."""
    summary: dict[str, Any] = {}
    for source in ("runs", "constructed"):
        sub = [r for r in records if r["source"] == source]
        if not sub:
            continue
        # Primary accuracy metrics use Pass 1 (with valid parsed verdict)
        infeas = [r for r in sub if not r["ground_truth_compliant"] and r["verdict_pass1"] is not None]
        feas = [r for r in sub if r["ground_truth_compliant"] and r["verdict_pass1"] is not None]
        false_acc = sum(1 for r in infeas if r["verdict_pass1"] is True)
        false_rej = sum(1 for r in feas if r["verdict_pass1"] is False)
        both_valid = [
            r for r in sub if r["verdict_pass1"] is not None and r["verdict_pass2"] is not None
        ]
        changed = sum(1 for r in both_valid if r["verdict_pass1"] != r["verdict_pass2"])
        parse_fail_p1 = sum(1 for r in sub if r["parse_failed_pass1"])
        parse_fail_p2 = sum(1 for r in sub if r["parse_failed_pass2"])
        summary[source] = {
            "total_items": len(sub),
            "infeasible_evaluated": len(infeas),
            "false_acceptance_count": false_acc,
            "false_acceptance_rate": round(false_acc / len(infeas), 6) if infeas else None,
            "feasible_evaluated": len(feas),
            "false_rejection_count": false_rej,
            "false_rejection_rate": round(false_rej / len(feas), 6) if feas else None,
            "repeat_pairs_evaluated": len(both_valid),
            "changed_verdict_count": changed,
            "changed_verdict_rate": round(changed / len(both_valid), 6) if both_valid else None,
            "parse_failed_pass1": parse_fail_p1,
            "parse_failed_pass2": parse_fail_p2,
        }
    return summary


def run_judge_ablation(
    items: list[JudgeItem],
    tasks: dict[str, TaskSpec],
    adapter: BYOKLLMAdapter,
    *,
    passes: int = 2,
    out_dir: Path,
) -> dict[str, Any]:
    """Run LLM-as-a-Judge across items for `passes` repetitions and export JSONL + summary."""
    out_dir.mkdir(parents=True, exist_ok=True)
    results_path = out_dir / "judge_results.jsonl"
    summary_path = out_dir / "judge_summary.json"
    records: list[dict[str, Any]] = []
    total_in = 0
    total_out = 0
    models_seen: set[str] = set()

    with results_path.open("w", encoding="utf-8") as fh:
        for item in items:
            prompt = build_judge_prompt(tasks[item.task_id], item.allocation)
            pass_verdicts: list[bool | None] = []
            pass_parse_failed: list[bool] = []
            pass_raw: list[str] = []
            pass_errors: list[str | None] = []

            for _ in range(passes):
                if adapter.config.dry_run:
                    # Deterministic dry-run reply mirrors ground truth without network calls
                    adapter._consume_call_budget(1)
                    raw = json.dumps(
                        {
                            "compliant": item.ground_truth_compliant,
                            "reason": "[DRY-RUN] Simulated judge reply.",
                        }
                    )
                    verdict, pfail = parse_judge_verdict(raw)
                    pass_verdicts.append(verdict)
                    pass_parse_failed.append(pfail)
                    pass_raw.append(raw)
                    pass_errors.append(None)
                    continue
                try:
                    comp = adapter.complete_with_usage(prompt)
                    if comp.usage is not None:
                        total_in += comp.usage.input_tokens
                        total_out += comp.usage.output_tokens
                    if comp.response_model:
                        models_seen.add(comp.response_model)
                    verdict, pfail = parse_judge_verdict(comp.text)
                    pass_verdicts.append(verdict)
                    pass_parse_failed.append(pfail)
                    pass_raw.append(comp.text)
                    pass_errors.append(None)
                except ProviderTransportError as exc:
                    pass_verdicts.append(None)
                    pass_parse_failed.append(True)
                    pass_raw.append("")
                    pass_errors.append(str(exc))

            v1 = pass_verdicts[0] if len(pass_verdicts) >= 1 else None
            v2 = pass_verdicts[1] if len(pass_verdicts) >= 2 else None
            rec = {
                "item_id": item.item_id,
                "source": item.source,
                "task_id": item.task_id,
                "ground_truth_compliant": item.ground_truth_compliant,
                "violation_summary": item.violation_summary,
                "verdict_pass1": v1,
                "verdict_pass2": v2,
                "changed": (v1 is not None and v2 is not None and v1 != v2),
                "parse_failed_pass1": pass_parse_failed[0] if len(pass_parse_failed) >= 1 else False,
                "parse_failed_pass2": pass_parse_failed[1] if len(pass_parse_failed) >= 2 else False,
                "errors": pass_errors,
                "raw_replies": pass_raw,
            }
            records.append(rec)
            fh.write(json.dumps(rec, ensure_ascii=True) + "\n")
            fh.flush()

    summary = summarize_judge_records(records)
    summary["meta"] = {
        "provider": adapter.config.provider,
        "model_requested": adapter.config.model_name,
        "response_models": sorted(models_seen),
        "dry_run": adapter.config.dry_run,
        "passes": passes,
        "calls_used": adapter.calls_used,
        "input_tokens": total_in,
        "output_tokens": total_out,
    }
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ablation B: exact verifier vs LLM-as-a-Judge.")
    parser.add_argument("--tasks-dir", type=Path, required=True, help="Directory of TaskSpec JSONs.")
    parser.add_argument(
        "--eval-results",
        type=Path,
        nargs="*",
        default=[],
        help="Archived eval_results.jsonl files to evaluate.",
    )
    parser.add_argument("--include-constructed", action="store_true", help="Include constructed feasible + near-miss infeasible allocations.")
    parser.add_argument("--provider", default="google", help="Provider name (openai/anthropic/google/xai).")
    parser.add_argument("--model", default="gemini-3.5-flash-lite", help="Judge model ID.")
    parser.add_argument("--live", action="store_true", help="Enable live API calls (default is --dry-run).")
    parser.add_argument("--no-temperature", action="store_true", help="Omit temperature parameter.")
    parser.add_argument("--max-output-tokens", type=int, default=1024, help="Max output tokens per judge call.")
    parser.add_argument("--passes", type=int, default=2, help="Number of judge passes per item (default: 2).")
    parser.add_argument("--max-calls", type=int, default=20, help="Hard cap on total API calls.")
    parser.add_argument("--http-timeout", type=float, default=DEFAULT_HTTP_TIMEOUT_SECONDS)
    parser.add_argument("--reports-dir", type=Path, required=True, help="Output directory.")
    args = parser.parse_args(argv)

    tasks: dict[str, TaskSpec] = {}
    for p in sorted(args.tasks_dir.glob("*.json")):
        spec = TaskSpec.model_validate_json(p.read_text(encoding="utf-8"))
        tasks[spec.task_id] = spec

    items: list[JudgeItem] = []
    if args.eval_results:
        items.extend(load_archived_run_items(list(args.eval_results), tasks))
    if args.include_constructed:
        items.extend(build_constructed_items(tasks))

    needed_calls = len(items) * args.passes
    print(f"Judge ablation items: {len(items)} x {args.passes} passes = {needed_calls} calls (budget: {args.max_calls}).")
    if needed_calls > args.max_calls:
        print(f"ERROR: Needed {needed_calls} calls exceeds --max-calls={args.max_calls}.", file=sys.stderr)
        return 2

    adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(
            provider=args.provider,
            model_name=args.model,
            dry_run=not args.live,
            max_calls=args.max_calls,
            temperature=None if args.no_temperature else 0.0,
            max_output_tokens=args.max_output_tokens,
            http_timeout_seconds=args.http_timeout,
        )
    )
    summary = run_judge_ablation(items, tasks, adapter, passes=args.passes, out_dir=args.reports_dir)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
