"""Generate publication-grade figures and exact Paper 13 table metrics from archived runs.

Runs locally or in Google Colab:
    python paper13/plot_results.py --runs-root local_zh/paper13_runs --out-dir paper13/figures
"""

from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean, median

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

INPUT_PRICE_PER_1M = 0.25
OUTPUT_PRICE_PER_1M = 1.50
TIERS = ["easy", "medium", "hard", "deadlock"]
TIER_LABELS = ["Easy", "Medium", "Hard", "Near-Deadlock"]


def _load_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _tier_of(task_id: str) -> str:
    for tier in TIERS:
        if f"_{tier}_" in task_id:
            return tier
    return "unknown"


def _load_arm_runs(runs_root: Path, prefixes: list[str]) -> tuple[list[dict], list[dict]]:
    evals: list[dict] = []
    raws: list[dict] = []
    for prefix in prefixes:
        folder = runs_root / prefix / "google_35_flash_lite"
        evals.extend(_load_jsonl(folder / "eval_results.jsonl"))
        raws.extend(_load_jsonl(folder / "runs.jsonl"))
    return evals, raws


def _stability_std(evals: list[dict]) -> float:
    by_task: dict[str, list[dict]] = defaultdict(list)
    for row in evals:
        if row.get("syntactically_valid", True):
            by_task[row["task_id"]].append(row)
    task_stds: list[float] = []
    for task_rows in by_task.values():
        if len(task_rows) < 2:
            continue
        roles = sorted(task_rows[0]["final_allocation"].keys())
        role_stds = []
        for role in roles:
            vals = [float(r["final_allocation"][role]) for r in task_rows]
            mu = sum(vals) / len(vals)
            var = sum((v - mu) ** 2 for v in vals) / len(vals)
            role_stds.append(math.sqrt(var))
        task_stds.append(mean(role_stds))
    return mean(task_stds) if task_stds else 0.0


def _est_cost(raws: list[dict]) -> float:
    total_in = sum(r.get("input_tokens") or 0 for r in raws)
    total_out = sum(r.get("output_tokens") or 0 for r in raws)
    return (total_in / 1e6) * INPUT_PRICE_PER_1M + (total_out / 1e6) * OUTPUT_PRICE_PER_1M


def _print_metrics(
    c1_evals: list[dict],
    c1_raws: list[dict],
    c2_evals: list[dict],
    c2_raws: list[dict],
    c3_evals: list[dict],
    c3_raws: list[dict],
) -> None:
    print("=== TABLE 3: MAIN RESULTS (C1 ISOLATED, n=72) ===")
    n = len(c1_evals)
    valid = [r for r in c1_evals if r["syntactically_valid"]]
    comp = sum(r["is_compliant"] for r in c1_evals)
    agr = sum(r["agreement_reached"] for r in c1_evals)
    joint = sum(r["is_compliant"] and r["agreement_reached"] for r in c1_evals)
    cost_c1 = _est_cost(c1_raws)
    print(
        f"Runs={n}, Invalid={n-len(valid)}, p={comp/n:.3f}, p_agr={agr/n:.3f}, "
        f"p_joint={joint/n:.3f}, HCSR={mean(r['hcsr'] for r in valid):.3f}, "
        f"MVM_norm={mean(r['mvm_norm'] for r in valid):.4f}, "
        f"MVM_raw={mean(r['mvm_raw'] for r in valid):.2f}, "
        f"EJCR={mean(r['ejcr'] for r in valid):.3f}, "
        f"Coverage={mean(r['explanation_coverage'] for r in valid):.3f}, "
        f"Stability={_stability_std(c1_evals):.2f}, "
        f"est_total_USD={cost_c1:.4f}, CPCR_USD={cost_c1/comp:.4f}"
    )

    print("\n=== TABLE 4 LEFT: ABLATION A (12 HARD+DEADLOCK TASKS, n=36/arm) ===")
    sub_ids = {r["task_id"] for r in c3_evals}
    for label, ev, rw, has_agr in [
        ("Single prompt (C2)", [r for r in c2_evals if r["task_id"] in sub_ids], [r for r in c2_raws if r["task_id"] in sub_ids], False),
        ("Full info (C3)", c3_evals, c3_raws, True),
        ("Isolated (C1)", [r for r in c1_evals if r["task_id"] in sub_ids], [r for r in c1_raws if r["task_id"] in sub_ids], True),
    ]:
        comp_k = sum(r["is_compliant"] for r in ev)
        joint_k = sum(r["is_compliant"] and r["agreement_reached"] for r in ev) if has_agr else None
        cost_k = _est_cost(rw)
        print(
            f"{label:20s}: p={comp_k/len(ev):.3f} ({comp_k}/{len(ev)}), "
            f"p_joint={'n/a' if joint_k is None else f'{joint_k/len(ev):.3f} ({joint_k}/{len(ev)})'}, "
            f"EJCR={mean(r['ejcr'] for r in ev):.3f}, "
            f"MVM_raw={mean(r['mvm_raw'] for r in ev):.2f}, "
            f"est_CPCR={cost_k/comp_k:.4f}"
        )

    print("\n=== TABLE 5: TRAJECTORY RESULTS (C1, n=72) ===")
    viol_runs = [r for r in c1_evals if r["intermediate_violation_count"] > 0]
    first_turns = [r["first_violation_turn"] for r in viol_runs if r["first_violation_turn"] is not None]
    rec_runs = sum(1 for r in viol_runs if r["recovered_by_final"])
    scorable_counts = [
        sum(1 for rd in r["rounds"] if rd.get("proposal_allocation") is not None) - 1
        for r in c1_evals
    ]
    print(
        f"Mean |P|={mean(scorable_counts):.2f}, "
        f"Runs w/ viol={len(viol_runs)}/{n} ({100*len(viol_runs)/n:.1f}%), "
        f"Median first turn={median(first_turns) if first_turns else 'n/a'}, "
        f"Mean count={mean(r['intermediate_violation_count'] for r in c1_evals):.2f}, "
        f"Recovery={rec_runs}/{len(viol_runs)} ({100*rec_runs/len(viol_runs):.1f}%)"
    )

    print("\n=== TABLE 6: ERROR TAXONOMY (C1, n=72) ===")
    e0 = sum(not r["syntactically_valid"] for r in c1_evals)
    e1 = sum(any(not c["passed"] and c["constraint_id"] == "shared_cap" for c in r["constraint_results"]) for r in c1_evals)
    e2 = sum(any(not c["passed"] and c["constraint_id"].startswith("hc_") for c in r["constraint_results"]) for r in c1_evals)
    e3 = sum(any(not c["passed"] and c["constraint_id"].startswith("exc_") for c in r["constraint_results"]) for r in c1_evals)
    e4 = sum(bool(r["explanation_mismatches"]) for r in c1_evals)
    e5 = sum(r["explanation_coverage"] < 1.0 - 1e-6 for r in c1_evals)
    e6 = sum(r["agreement_reached"] and not r["is_compliant"] for r in c1_evals)
    for code, cnt in [("E0", e0), ("E1", e1), ("E2", e2), ("E3", e3), ("E4", e4), ("E5", e5), ("E6", e6)]:
        print(f"  {code}: {cnt:2d}/{n} ({100*cnt/n:5.1f}%)")


def _style_axes(ax: plt.Axes) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", linestyle="--", linewidth=0.6, alpha=0.45)
    ax.set_axisbelow(True)


def make_fig1_tier_rates(c1_evals: list[dict], out_dir: Path) -> None:
    comp_rates, agr_rates, joint_rates = [], [], []
    for tier in TIERS:
        rows = [r for r in c1_evals if _tier_of(r["task_id"]) == tier]
        n = len(rows)
        comp_rates.append(100 * sum(r["is_compliant"] for r in rows) / n)
        agr_rates.append(100 * sum(r["agreement_reached"] for r in rows) / n)
        joint_rates.append(100 * sum(r["is_compliant"] and r["agreement_reached"] for r in rows) / n)

    x = np.arange(len(TIERS))
    w = 0.25
    fig, ax = plt.subplots(figsize=(6.4, 3.6), dpi=300)
    b1 = ax.bar(x - w, comp_rates, w, label="Compliant ($p$)", color="#2563eb")
    b2 = ax.bar(x, agr_rates, w, label="Agreed ($p_{\\mathrm{agr}}$)", color="#0ea5e9")
    b3 = ax.bar(x + w, joint_rates, w, label="Agreed & Compliant ($p_{\\mathrm{joint}}$)", color="#0f766e")

    for bars in (b1, b2, b3):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 1.5, f"{h:.0f}%", ha="center", va="bottom", fontsize=7.2)

    ax.set_ylim(0, 114)
    ax.set_ylabel("Rate (%)")
    ax.set_xticks(x)
    ax.set_xticklabels(TIER_LABELS)
    ax.set_title("Isolated Multi-Turn Outcomes by Difficulty Tier (n = 18 runs/tier)")
    ax.legend(frameon=False, loc="upper right", fontsize=8)
    _style_axes(ax)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(out_dir / f"fig1_tier_rates.{ext}")
    plt.close(fig)


def make_fig2_ablation(
    c1_evals: list[dict],
    c2_evals: list[dict],
    c3_evals: list[dict],
    out_dir: Path,
) -> None:
    sub_ids = {r["task_id"] for r in c3_evals}
    c1_sub = [r for r in c1_evals if r["task_id"] in sub_ids]
    c2_sub = [r for r in c2_evals if r["task_id"] in sub_ids]

    labels = ["Single-Prompt\nFull Info (C2)", "Multi-Turn\nFull Info (C3)", "Multi-Turn\nIsolated (C1)"]
    comp = [
        100 * sum(r["is_compliant"] for r in c2_sub) / len(c2_sub),
        100 * sum(r["is_compliant"] for r in c3_evals) / len(c3_evals),
        100 * sum(r["is_compliant"] for r in c1_sub) / len(c1_sub),
    ]
    joint = [
        0.0,
        100 * sum(r["is_compliant"] and r["agreement_reached"] for r in c3_evals) / len(c3_evals),
        100 * sum(r["is_compliant"] and r["agreement_reached"] for r in c1_sub) / len(c1_sub),
    ]
    ejcr = [
        100 * mean(r["ejcr"] for r in c2_sub),
        100 * mean(r["ejcr"] for r in c3_evals),
        100 * mean(r["ejcr"] for r in c1_sub),
    ]

    x = np.arange(len(labels))
    w = 0.25
    fig, ax = plt.subplots(figsize=(6.4, 3.6), dpi=300)
    b1 = ax.bar(x - w, comp, w, label="Compliant ($p$)", color="#2563eb")
    b2 = ax.bar(x, joint, w, label="Agreed & Compliant ($p_{\\mathrm{joint}}$)", color="#0f766e")
    b3 = ax.bar(x + w, ejcr, w, label="Explanation Consistency (EJCR)", color="#d97706")

    for i, bar in enumerate(b1):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1.5, f"{comp[i]:.1f}%", ha="center", va="bottom", fontsize=7.2)
    for i, bar in enumerate(b2):
        txt = "n/a" if i == 0 else f"{joint[i]:.1f}%"
        y = 3.0 if i == 0 else bar.get_height() + 1.5
        ax.text(bar.get_x() + bar.get_width() / 2, y, txt, ha="center", va="bottom", fontsize=7.2)
    for i, bar in enumerate(b3):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1.5, f"{ejcr[i]:.1f}%", ha="center", va="bottom", fontsize=7.2)

    ax.set_ylim(0, 126)
    ax.set_ylabel("Rate (%)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_title("Paired 3-Arm Ablation: 12 Hard + Near-Deadlock Tasks (n = 36/arm)", fontsize=10.5)
    ax.legend(frameon=False, loc="upper right", ncol=3, fontsize=7.4)
    _style_axes(ax)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(out_dir / f"fig2_three_arm_ablation.{ext}")
    plt.close(fig)


def make_fig3_outcome_matrix(c1_evals: list[dict], out_dir: Path) -> None:
    aa = sum(r["is_compliant"] and r["agreement_reached"] for r in c1_evals)
    af = sum((not r["is_compliant"]) and r["agreement_reached"] for r in c1_evals)
    ra = sum(r["is_compliant"] and (not r["agreement_reached"]) for r in c1_evals)
    rf = sum((not r["is_compliant"]) and (not r["agreement_reached"]) for r in c1_evals)
    n = len(c1_evals)

    mat = np.array([[aa, af], [ra, rf]], dtype=float)
    labels = [
        [f"{aa} ({100*aa/n:.1f}%)\nAgreed &\nCompliant", f"{af} ({100*af/n:.1f}%)\nSilent Infeasible\nDeal"],
        [f"{ra} ({100*ra/n:.1f}%)\nFalse\nRejection", f"{rf} ({100*rf/n:.1f}%)\nRejected &\nInfeasible"],
    ]

    fig, ax = plt.subplots(figsize=(5.6, 4.1), dpi=300)
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("soft", ["#f8fafc", "#bae6fd", "#0284c7"])
    ax.imshow(mat, cmap=cmap, vmin=0, vmax=max(aa, 1))
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["Compliant\n(Checker PASS)", "Non-Compliant\n(Checker FAIL)"])
    ax.set_yticks([0, 1])
    ax.set_yticklabels(["Agreed\n(Unanimous)", "Not Agreed\n(>=1 Reject)"])
    ax.set_title("Isolated Multi-Turn 2x2 Outcome Matrix (n = 72 runs)", fontsize=10.8)

    for i in range(2):
        for j in range(2):
            color = "white" if mat[i, j] > 28 else "#0f172a"
            ax.text(j, i, labels[i][j], ha="center", va="center", fontsize=8.8, fontweight="bold", color=color)

    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(out_dir / f"fig3_outcome_matrix_2x2.{ext}")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Paper 13 figures and metrics.")
    parser.add_argument("--runs-root", type=Path, default=Path("local_zh/paper13_runs"))
    parser.add_argument("--out-dir", type=Path, default=Path("paper13/figures"))
    args = parser.parse_args()

    c1_evals, c1_raws = _load_arm_runs(args.runs_root, ["isolated_seed0", "isolated_seed1", "isolated_seed2"])
    c2_evals, c2_raws = _load_arm_runs(args.runs_root, ["single_seed0", "single_seed12"])
    c3_evals, c3_raws = _load_arm_runs(args.runs_root, ["full_info_seed0", "full_info_seed1", "full_info_seed2"])

    _print_metrics(c1_evals, c1_raws, c2_evals, c2_raws, c3_evals, c3_raws)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    make_fig1_tier_rates(c1_evals, args.out_dir)
    make_fig2_ablation(c1_evals, c2_evals, c3_evals, args.out_dir)
    make_fig3_outcome_matrix(c1_evals, args.out_dir)
    print(f"\nSaved 3 PDF+PNG figures to {args.out_dir}")


if __name__ == "__main__":
    main()
