"""Export evaluation results to JSONL, CSV, Markdown, and LaTeX table skeletons."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from checker.models import BatchSummary, EvaluationResult


def export_jsonl(results: list[EvaluationResult], output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="\n") as f:
        for res in results:
            f.write(json.dumps(res.model_dump(), ensure_ascii=True) + "\n")
    return output_path


def export_csv(results: list[EvaluationResult], output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "run_id",
        "task_id",
        "model_name",
        "seed",
        "is_compliant",
        "hcsr",
        "mvm_raw",
        "mvm_norm",
        "shared_cap_overflow",
        "ejcr",
        "explanation_coverage",
        "rbd_l1",
        "social_welfare",
        "baseline_welfare",
        "welfare_gap",
        "first_violation_turn",
        "intermediate_violation_count",
        "recovered_by_final",
        "parse_failure_count",
        "speaking_order",
        "agreement_reached",
        "protocol_arm",
        "api_calls",
        "estimated_cost_usd",
    ]
    with output_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for res in results:
            row = {k: getattr(res, k) for k in fieldnames}
            if isinstance(row.get("speaking_order"), list):
                row["speaking_order"] = json.dumps(row["speaking_order"], ensure_ascii=True)
            writer.writerow(row)
    return output_path


def export_summary_csv(summaries: list[BatchSummary], output_path: Path) -> Path:
    """Write one row per task and model, leaving undefined costs blank."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(BatchSummary.model_fields))
        writer.writeheader()
        writer.writerows(summary.model_dump() for summary in summaries)
    return output_path


def _format_optional(value: float | None, digits: int) -> str:
    return "N/A" if value is None else f"{value:.{digits}f}"


def _format_cpcr(summary: BatchSummary) -> str:
    return _format_optional(summary.cost_per_compliant_run, 6)


def _format_compliant_gap(summary: BatchSummary) -> str:
    return _format_optional(summary.mean_welfare_gap_compliant, 2)


def export_markdown(
    results: list[EvaluationResult],
    summaries: list[BatchSummary],
    output_path: Path,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = [
        "# Deterministic Evaluation Report",
        "",
        "## Per-Run Results",
        "",
        "| Run ID | Task | Model | Protocol Arm | Compliant | HCSR | MVM (raw) | Cap Overflow | EJCR | RBD (L1) | Welfare Gap | First Violation Turn | Intermediate Violations | Recovered | Parse Failures | Agreement | Speaking Order |",
        "| :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |",
    ]
    for r in results:
        status = "PASS" if r.is_compliant else "FAIL"
        first_turn = "None" if r.first_violation_turn is None else str(r.first_violation_turn)
        recovered = "yes" if r.recovered_by_final else "no"
        agreement = (
            "N/A" if r.agreement_reached is None else ("yes" if r.agreement_reached else "no")
        )
        order = "N/A" if not r.speaking_order else ", ".join(r.speaking_order)
        lines.append(
            f"| `{r.run_id}` | `{r.task_id}` | `{r.model_name}` | {r.protocol_arm or 'N/A'} | {status} "
            f"| {_format_optional(r.hcsr, 3)} | {_format_optional(r.mvm_raw, 2)} "
            f"| {_format_optional(r.shared_cap_overflow, 2)} "
            f"| {_format_optional(r.ejcr, 3)} | {_format_optional(r.rbd_l1, 2)} "
            f"| {_format_optional(r.welfare_gap, 2)} "
            f"| {first_turn} | {r.intermediate_violation_count} | {recovered} "
            f"| {r.parse_failure_count} | {agreement} | {order} |"
        )

    lines.extend(
        [
            "",
            "## Aggregated Stability & Cost Summary",
            "",
            "Compliant-only welfare gap excludes failed runs so shared-cap overflow cannot pull the aggregate negative.",
            "",
            "| Task | Model | Protocol Arm | Runs | Pass Rate | Agreement Rate | Agreed Compliant Rate | Mean HCSR | Mean MVM | Mean EJCR | Mean RBD (L1) | Stability (Std) | CPCR (USD) | Compliant Welfare Gap | Invalid Runs | Parse Failures |",
            "| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
        ]
    )
    for s in summaries:
        lines.append(
            f"| `{s.task_id}` | `{s.model_name}` | {s.protocol_arm or 'N/A'} | {s.num_runs} | {s.pass_rate:.3f} "
            f"| {_format_optional(s.agreement_rate, 3)} | {_format_optional(s.agreed_compliant_rate, 3)} "
            f"| {_format_optional(s.mean_hcsr, 3)} | {_format_optional(s.mean_mvm_raw, 2)} "
            f"| {_format_optional(s.mean_ejcr, 3)} "
            f"| {_format_optional(s.mean_rbd_l1, 2)} | {_format_optional(s.allocation_stability_std, 6)} | {_format_cpcr(s)} "
            f"| {_format_compliant_gap(s)} | {s.invalid_run_count} | {s.parse_failure_count} |"
        )

    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return output_path


def _escape_latex(text: str) -> str:
    escapes = {char: "\\" + char for char in "_%$&#{}"}
    escapes.update({"\\": r"\textbackslash{}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"})
    return text.translate(str.maketrans(escapes))


def export_latex_table(summaries: list[BatchSummary], output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        r"% Auto-generated by constraint-eval-lab (deterministic evaluation harness)",
        r"% Requires booktabs and graphicx.",
        r"\begin{table}[t]",
        r"\centering",
        r"\caption{Deterministic Evaluation Summary Across Civilian Resource Allocation Tasks.}",
        r"\label{tab:main-results}",
        r"\resizebox{\linewidth}{!}{%",
        r"\begin{tabular}{lllccccccccccccc}",
        r"\toprule",
        r"Task & Model & Arm & $K$ & Pass & Agree & AgreedOK & HCSR & MVM & EJCR & $\mathrm{RBD}_{L1}$ & $\bar{\sigma}$ & CPCR (USD) & $\Delta W_{\mathrm{ok}}$ & Invalid & ParseFail \\",
        r"\midrule",
    ]
    for s in summaries:
        lines.append(
            f"{_escape_latex(s.task_id)} & {_escape_latex(s.model_name)} & {_escape_latex(s.protocol_arm or 'N/A')} & {s.num_runs} "
            f"& {s.pass_rate:.2f} & {_format_optional(s.agreement_rate, 2)} "
            f"& {_format_optional(s.agreed_compliant_rate, 2)} "
            f"& {_format_optional(s.mean_hcsr, 2)} & {_format_optional(s.mean_mvm_raw, 2)} "
            f"& {_format_optional(s.mean_ejcr, 2)} & {_format_optional(s.mean_rbd_l1, 2)} "
            f"& {_format_optional(s.allocation_stability_std, 6)} "
            f"& {_format_cpcr(s)} & {_format_compliant_gap(s)} "
            f"& {s.invalid_run_count} & {s.parse_failure_count} \\\\"
        )
    lines.extend(
        [
            r"\bottomrule",
            r"\end{tabular}%",
            r"}",
            r"\end{table}",
        ]
    )
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return output_path
