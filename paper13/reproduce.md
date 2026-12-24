# Reproducing the Paper 13 Tables and Figures

This guide maps each planned table and figure in `paper13/main.tex` to the command that produces its data.

**Status:** no model results exist yet. Offline commands were tested on `main` at `062b9c0`. Live commands have not been run. Items marked **W3-03** are specified in `SPEC.md` v0.3.2 but are not yet in the CLI. Files committed in `reports/` are scripted output and must never fill a paper table.

## 1. Setup

Requires Python 3.11 or later. Run everything from the repository root.

```bash
pip install -e ".[dev]"
```

```bash
pytest -q
```

## 2. One-Command Offline Check

This runs the 24-task suite in both modes, with no API key and no cost. Each of the two batches should report 72 compliant runs, because dry runs return the reference allocation.

```bash
for mode in byok negotiate; do python -m runners.cli --mode "$mode" --dry-run --suite v1 --seeds 0 1 2 --max-calls 864 --reports-dir "/tmp/paper13_check/$mode"; done
```

## 3. Settings for Live Runs

**Do not start yet.** These must be resolved first:

- **Suite design:** S1 and S2 in `DISPATCH/inbox/w3_suite_v1_review.md`.
- **Provider settings:** S3 in the same file. Some current models reject the default sampling settings.
- **Engineering (W3-03):** the raw archive (G1) and the reply-parsing fixes (G2, G3) in `DISPATCH/inbox/w2_12_greenlight.md`.

Set these once per model. Prices are in USD per million tokens. Record the date you checked them.

```bash
export PROVIDER="[TBD]" MODEL="[TBD]" OUT="$HOME/paper13_runs"
```

```bash
export EVAL_INPUT_COST_PER_1M="[TBD]" EVAL_OUTPUT_COST_PER_1M="[TBD]"
```

Also set the key for your provider in the environment: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GOOGLE_API_KEY`, or `XAI_API_KEY`. Never write a key in a file that will be shared.

- **Seeds.** With three roles, seeds `0 1 2` give each speaking order once. Use a multiple of three to keep them balanced.
- **Output folders.** Give each mode and model its own folder. The CLI overwrites earlier files, and all arms use the same model name in their output.
- **Sampling.** The CLI requests `--temperature 0.0` and `--max-output-tokens 2048` from every provider by default. Record any model that needs different settings.
- **Calls.** For 24 three-role tasks, three seeds, and three rounds, budget for up to 864 calls for C1 and 72 for C2, per model. C3 needs up to 432, because it covers 12 tasks. The CLI prints its estimate before starting.

## 4. Commands

**C1. Isolated multi-turn negotiation**

```bash
python -m runners.cli --mode negotiate --live --provider "$PROVIDER" --model "$MODEL" --suite v1 --seeds 0 1 2 --rounds 3 --reports-dir "$OUT/isolated/$PROVIDER"
```

**C2. Single prompt with full information**

```bash
python -m runners.cli --mode byok --live --provider "$PROVIDER" --model "$MODEL" --suite v1 --seeds 0 1 2 --max-calls 72 --reports-dir "$OUT/single/$PROVIDER"
```

The default limit in single-prompt mode is 10 calls, so `--max-calls` is required here.

**C3. Multi-turn with full information (W3-03, flag not yet available)**

This arm covers the 12 `hard` and `near_deadlock` tasks. Copy them to one folder first:

```bash
mkdir -p "$OUT/subset" && cp tasks/suite_v1/v1_*_hard_*.json tasks/suite_v1/v1_*_deadlock_*.json "$OUT/subset/"
```

```bash
python -m runners.cli --mode negotiate --full-info --live --provider "$PROVIDER" --model "$MODEL" --tasks-dir "$OUT/subset" --seeds 0 1 2 --rounds 3 --reports-dir "$OUT/full_info/$PROVIDER"
```

Compare the three arms on these 12 tasks only, using the matching rows from C1 and C2. Do not rerun C1 or C2 for the subset.

**C4. Offline rescoring (W3-03, not yet available)**

`--rescore` will rebuild every report from `runs.jsonl` without model calls. Exact arguments: `[TBD: after W3-03]`.

## 5. Table and Figure Map

| Item in `main.tex` | Data source | What remains to be built |
| :--- | :--- | :--- |
| Table 1, constraint types | `SPEC.md`, Section 4.2 | Nothing; definitions only |
| Table 2, tiers | `tasks/suite_v1/` and the script below | Recompute after S1 and S2 are fixed |
| Table 3, main results | **C1:** `eval_results.csv`, `eval_summary.csv` | Averages by model across tasks |
| Fig. 1, rates by tier | **C1:** `eval_summary.csv` | A plotting script. Take tiers from the `difficulty` field in the task files; the reports omit it |
| Table 4 left, Ablation A | **C1**, **C2**, and **C3:** `eval_results.csv`, 12 tasks | C3 (W3-03) and a paired comparison by task |
| Table 4 right, Ablation B | `final_allocation` in `eval_results.jsonl` from **C1** and **C2** | A judge script. No CLI mode exists |
| Table 5, trajectories | **C1:** `eval_results.csv` | The number of scorable proposals, $\lvert P \rvert$, is not exported |
| Table 6, error taxonomy | **C1:** `eval_results.jsonl` | A counting script using the signals below |
| Section 6 transcript excerpts | `rounds` in `eval_results.jsonl` | Selection by hand |
| Section 3 worked examples | `tasks/corp_budget_001.json` | Nothing; arithmetic |

**Feasible share for Table 2.** This prints the tier, the number of feasible allocations, and their percentage of whole-unit allocations within capacity:

```bash
python - <<'PY'
from math import comb
from pathlib import Path
from checker.solver import count_feasible_allocations
from tasks.loader import load_all_tasks
for t in load_all_tasks(Path("tasks/suite_v1")).values():
    n = count_feasible_allocations(t)
    print(t.difficulty, t.task_id, n, round(100 * n / comb(int(t.shared_cap) + 3, 3), 4))
PY
```

**Notes for aggregation**

- `eval_summary.csv` has one row per task and model. The paper reports one row per model, so average over tasks. Sum counts and costs instead of averaging them.
- Compute CPCR from total cost and total compliant runs, not as an average of per-task values.
- Blank cells mean undefined or unknown. Never replace them with 0.
- Report the contents of `interrupted_runs.json` with every table that uses the same folder.

**Error signals in `eval_results.jsonl`**

| Label | Signal |
| :--- | :--- |
| E0 | `syntactically_valid` is false |
| E1 | The `shared_cap` check failed |
| E2 | A failed check whose ID is a role constraint in the task file |
| E3 | A failed check whose ID is a conditional exception in the task file |
| E4 | `explanation_mismatches` is not empty |
| E5 | `explanation_coverage` is below 1 |
| E6 | `agreement_reached` is true and `is_compliant` is false |

## 6. Build the Paper

Requires a LaTeX installation with `llncs.cls` and `splncs04.bst`. On Debian or Ubuntu, `texlive-publishers` provides both.

```bash
(cd paper13 && pdflatex main && bibtex main && pdflatex main && pdflatex main)
```

For the arXiv layout, change `\arxivfalse` to `\arxivtrue` near the top of `main.tex`.

## 7. Anonymous Artifact

This packs only the files a reviewer needs, without Git history, task boards, or author details:

```bash
git archive --format=zip --output=/tmp/paper13_artifact.zip HEAD SPEC.md pyproject.toml checker runners tasks tests paper13/reproduce.md
```

Before sharing it:

- [ ] Unzip it into an empty folder and run Sections 1 and 2.
- [ ] Search it for names, usernames, email addresses, and repository links.
- [ ] Replace the project name `constraint-eval-lab`. A search for it would lead to the public repository, and it appears in `SPEC.md`, `pyproject.toml`, `checker/`, and `runners/`.
- [ ] Check that run records contain no API keys or account details.
- [ ] Confirm the venue's anonymity policy: `[VERIFY_OFFICIAL_PAGE]`.

Hosted models change over time, so live reruns may not match the published numbers. Rescoring the archived runs should match exactly.
