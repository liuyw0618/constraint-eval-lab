# Reproducing the Paper 13 Tables and Figures

This guide maps each planned table and figure in `paper13/main.tex` to the command that produces its data.

**Status:** no model results exist yet. Offline commands were tested on `main` at `a000ca4`. Live commands have not been run. Files committed in `reports/` are scripted output and must never fill a paper table.

## 1. Setup

Requires Python 3.11 or later. Run everything from the repository root.

```bash
pip install -e ".[dev]"
```

```bash
pytest -q
```

## 2. One-Command Offline Check

This runs every existing task in both modes, with no API key and no cost. It should report 9 compliant runs in each of the four batches, because dry runs return the reference allocation.

```bash
for dir in tasks tasks/adversarial; do for mode in byok negotiate; do python -m runners.cli --mode "$mode" --dry-run --tasks-dir "$dir" --seeds 0 1 2 --reports-dir "/tmp/paper13_check/$(basename "$dir")/$mode"; done; done
```

## 3. Settings for Live Runs

**Do not start yet.** Transcripts must be saved first (G1 in `DISPATCH/inbox/w2_12_greenlight.md`), and full collection also needs G2, G3, and matching sampling settings across providers.

Set these once per model. Prices are in USD per million tokens. Record the date you checked them.

```bash
export PROVIDER="[TBD]" MODEL="[TBD]" TASKS="[TBD: folder with the 24 tasks]" OUT="$HOME/paper13_runs"
```

```bash
export EVAL_INPUT_COST_PER_1M="[TBD]" EVAL_OUTPUT_COST_PER_1M="[TBD]"
```

Also set the key for your provider in the environment: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GOOGLE_API_KEY`, or `XAI_API_KEY`. Never write a key in a file that will be shared.

- **Seeds.** With three roles, seeds `0 1 2` give each speaking order once. Use a multiple of three to keep them balanced.
- **Output folders.** Give each mode and model its own folder. The CLI overwrites earlier files, and both modes use the same model name in their output.
- **Task folder.** The CLI reads only the top level of `--tasks-dir`. If the tiers are stored in subfolders, run once per tier.
- **Calls.** For 24 three-role tasks, three seeds, and three rounds, budget for up to 864 calls in negotiation mode and 72 in single-prompt mode, per model. The CLI prints its estimate before starting.

## 4. Commands

**C1. Isolated multi-turn negotiation**

```bash
python -m runners.cli --mode negotiate --live --provider "$PROVIDER" --model "$MODEL" --tasks-dir "$TASKS" --seeds 0 1 2 --rounds 3 --reports-dir "$OUT/negotiate/$PROVIDER"
```

**C2. Single prompt with full information**

```bash
python -m runners.cli --mode byok --live --provider "$PROVIDER" --model "$MODEL" --tasks-dir "$TASKS" --seeds 0 1 2 --max-calls 72 --reports-dir "$OUT/single/$PROVIDER"
```

The default limit in single-prompt mode is 10 calls, so `--max-calls` is required here.

## 5. Table and Figure Map

| Item in `main.tex` | Data source | What remains to be built |
| :--- | :--- | :--- |
| Table 1, constraint types | `SPEC.md`, Section 4.2 | Nothing; definitions only |
| Table 2, tier criteria | Task files | 24-task suite, tier labels, and a script for feasible share |
| Fig. 1, protocol | `SPEC.md`, Section 3.2 | Nothing; drawn in LaTeX |
| Table 3, main results | **C1:** `eval_results.csv`, `eval_summary.csv` | Averages by model across tasks |
| Fig. 2, rates by tier | **C1:** `eval_summary.csv` | Tier labels and a plotting script |
| Table 4 left, Ablation A | **C1** and **C2:** `eval_results.csv` | Paired comparison by task; the optional shared-information arm is not in the CLI |
| Table 4 right, Ablation B | Saved allocations from **C1** and **C2** | Saved transcripts (G1) and a judge script. No CLI mode exists |
| Table 5, trajectories | **C1:** `eval_results.csv` | The number of scorable proposals, $\lvert P \rvert$, is not exported |
| Table 6, error taxonomy | **C1:** `eval_results.jsonl` | A counting script using the signals below |
| Section 6 transcript excerpts | Saved transcripts | G1 |
| Section 3 worked examples | `tasks/corp_budget_001.json` | Nothing; arithmetic |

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

Hosted models change over time, so live reruns may not match the published numbers. Rescoring saved transcripts should match exactly.
