# Reproducing the Paper 13 Tables and Figures

This guide maps each planned table and figure in `paper13/main.tex` to the command that produces its data.

**Status:** no results for the paper exist yet. Commands were tested offline on `main` at `c077da2`. Two 12-call live pilots have been reported, both on Gemini models, and neither is a paper result. Files committed in `reports/` are scripted output and must never fill a paper table.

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

**Check `DISPATCH/inbox/w3_08_greenlight.md` first.** It gives the pilot verdict for each provider. Of its remaining issues, R1, R2, and R4 are now fixed.

Set these once per model. Prices are in USD per million tokens. Use an exact model version, not an alias ending in `-latest`, because aliases change over time. After each batch, check that `response_model` is the same in every reply.

```bash
export PROVIDER="[TBD]" MODEL="[TBD]" OUT="$HOME/paper13_runs"
```

```bash
export EVAL_INPUT_COST_PER_1M="[TBD]" EVAL_OUTPUT_COST_PER_1M="[TBD]" EVAL_PRICE_CHECKED_DATE="[TBD: YYYY-MM-DD]"
```

Also set the key for your provider in the environment: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GOOGLE_API_KEY`, or `XAI_API_KEY`. Never write a key in a file that will be shared.

- **Seeds.** With three roles, seeds `0 1 2` give each speaking order once. Use a multiple of three to keep them balanced.
- **Output folders.** Give each mode and model its own folder. A run stops with an error if its folder already has a non-empty `runs.jsonl`. `--overwrite` turns this check off and erases the old transcripts, so never use it on paid runs.
- **Sampling.** The live commands below use the same settings for every model:
  - `--no-temperature` leaves temperature at the provider's default. Current Claude models reject other values, and Google advises against lowering it for Gemini 3. Without this flag, the CLI sends 0 to the models it believes accept it.
  - `--max-output-tokens 8192` sets one limit for all models. Without it, the limit is 8192 for models the CLI recognizes as reasoning models and 2048 for all others, including GPT-6.
- **Retries.** HTTP 429, 500, 502, 503, 504, and 529 (Anthropic overload), timeouts, and dropped connections are retried up to three times, after 2, 4, and 8 seconds. If all attempts fail, the run is interrupted and the batch moves on. These waits may be too short for a per-minute quota, so check your rate limits first.
- **Timeout.** Each attempt may take 120 seconds. Use `--http-timeout SECONDS` to change this, with the same value for every arm of a model.
- **Blank costs.** A run that needed a retry after a timeout or dropped connection has a blank cost, because the provider may have billed the lost attempt. Its token counts are still archived. A blank cost in any run also leaves the group's CPCR blank.
- **Interrupted runs.** Rerun the affected task and seed in a new folder. Join the two `runs.jsonl` files into a new file and rescore it with C4, which skips the interrupted entry. Report the calls and known tokens of both attempts.
- **Calls.** For 24 three-role tasks, three seeds, and three rounds, budget for up to 864 calls for C1 and 72 for C2, per model. C3 needs up to 432, because it covers 12 tasks. The CLI prints its estimate before starting.

## 4. Commands

**Pilot. One task, one seed, 12 calls**

```bash
mkdir -p "$OUT/pilot_task" && cp tasks/suite_v1/v1_budget_hard_13.json "$OUT/pilot_task/"
```

```bash
python -m runners.cli --mode negotiate --live --provider "$PROVIDER" --model "$MODEL" --tasks-dir "$OUT/pilot_task" --seeds 0 --rounds 3 --max-calls 12 --no-temperature --max-output-tokens 8192 --reports-dir "$OUT/pilot/$PROVIDER"
```

The pilot passes if all 12 calls complete, `interrupted_runs.json` is empty, `total_parse_failures` is 0, no `finish_reason` shows a cut-off reply (`length`, `max_tokens`, or `MAX_TOKENS`), token counts are present for every reply, and C4 reproduces the scores. The cost may be blank only because of a retry (see Section 3). Read the transcript as well.

**C1. Isolated multi-turn negotiation**

```bash
python -m runners.cli --mode negotiate --live --provider "$PROVIDER" --model "$MODEL" --suite v1 --seeds 0 1 2 --rounds 3 --no-temperature --max-output-tokens 8192 --reports-dir "$OUT/isolated/$PROVIDER"
```

To check the first results before paying for the rest, run C1 in two stages instead, seed 0 and then seeds 1 and 2:

```bash
python -m runners.cli --mode negotiate --live --provider "$PROVIDER" --model "$MODEL" --suite v1 --seeds 0 --rounds 3 --no-temperature --max-output-tokens 8192 --reports-dir "$OUT/isolated_seed0/$PROVIDER"
```

```bash
python -m runners.cli --mode negotiate --live --provider "$PROVIDER" --model "$MODEL" --suite v1 --seeds 1 2 --rounds 3 --no-temperature --max-output-tokens 8192 --reports-dir "$OUT/isolated_seeds12/$PROVIDER"
```

Then join the archives and run C4. Use the reports from C4 as the C1 results:

```bash
mkdir -p "$OUT/isolated/$PROVIDER" && cat "$OUT/isolated_seed0/$PROVIDER/runs.jsonl" "$OUT/isolated_seeds12/$PROVIDER/runs.jsonl" > "$OUT/isolated/$PROVIDER/runs.jsonl"
```

**C2. Single prompt with full information**

```bash
python -m runners.cli --mode byok --live --provider "$PROVIDER" --model "$MODEL" --suite v1 --seeds 0 1 2 --max-calls 72 --no-temperature --max-output-tokens 8192 --reports-dir "$OUT/single/$PROVIDER"
```

The default limit in single-prompt mode is 10 calls, so `--max-calls` is required here.

**C3. Multi-turn with full information**

This arm covers the 12 `hard` and `near_deadlock` tasks. Copy them to one folder first:

```bash
mkdir -p "$OUT/subset" && cp tasks/suite_v1/v1_*_hard_*.json tasks/suite_v1/v1_*_deadlock_*.json "$OUT/subset/"
```

```bash
python -m runners.cli --mode negotiate --full-info --live --provider "$PROVIDER" --model "$MODEL" --tasks-dir "$OUT/subset" --seeds 0 1 2 --rounds 3 --no-temperature --max-output-tokens 8192 --reports-dir "$OUT/full_info/$PROVIDER"
```

Compare the three arms on these 12 tasks only, using the matching rows from C1 and C2. Do not rerun C1 or C2 for the subset.

**C4. Offline rescoring**

This rebuilds every report from an archive without model calls. Set `ARM` to `isolated`, `single`, or `full_info`:

```bash
export ARM="isolated"
```

```bash
env -u EVAL_INPUT_COST_PER_1M -u EVAL_OUTPUT_COST_PER_1M python -m runners.cli --rescore "$OUT/$ARM/$PROVIDER/runs.jsonl" --suite v1 --reports-dir "$OUT/rescored/$ARM/$PROVIDER"
```

- `env -u` hides the prices, so that archived costs are kept. If both prices are set, costs are recalculated (see C5).

- Always pass `--suite v1`. The default is the three original tasks, and the command stops on unknown task IDs.
- Always pass a new `--reports-dir`. The default overwrites the files in `reports/`.
- Rescoring stops if a task file has changed since the run. `--accept-task-mismatch` continues with a warning, but the scores then describe different tasks. Never use it for paper results.
- Interrupted runs in the archive are skipped.

**C5. Recalculating costs with corrected prices**

Set both price variables to the corrected values. First list the runs whose cost was left blank although their token counts are known:

```bash
python - "$OUT/$ARM/$PROVIDER/runs.jsonl" <<'PY'
import json, sys
for line in open(sys.argv[1], encoding="utf-8"):
    r = json.loads(line)
    if r["estimated_cost_usd"] is None and None not in (r.get("input_tokens"), r.get("output_tokens")):
        print(r["run_id"], r["input_tokens"], r["output_tokens"])
PY
```

```bash
python -m runners.cli --rescore "$OUT/$ARM/$PROVIDER/runs.jsonl" --suite v1 --reports-dir "$OUT/repriced/$ARM/$PROVIDER"
```

**The second command fills in the blank costs of the listed runs without a warning.** Those values are minimums. If the list has any scored runs, report the cost and CPCR of every group that includes them as "at least". This assumes prices were set during the original run; otherwise every cost is blank and the list cannot separate the two cases. Runs without complete token counts keep their archived cost. The archive still holds the old prices, so record the new prices and the date you checked them.

## 5. Table and Figure Map

| Item in `main.tex` | Data source | What remains to be built |
| :--- | :--- | :--- |
| Table 1, constraint types | `SPEC.md`, Section 4.2 | Nothing; definitions only |
| Table 2, tiers | `tasks/suite_v1/` and the script below | Nothing; computed at `cac2490`. Recompute if constraints change |
| Table 3, main results | **C1:** `eval_results.csv`, `eval_summary.csv`, with costs from **C4** or **C5** | Averages by model across tasks |
| Fig. 1, rates by tier | **C1:** `eval_summary.csv` | A plotting script. Take tiers from the `difficulty` field in the task files; the reports omit it |
| Table 4 left, Ablation A | **C1**, **C2**, and **C3:** `eval_results.csv`, 12 tasks | Paired comparison by task |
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
- Blank cells mean undefined or unknown. Never replace them with 0. See C5 for costs that are only minimums.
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
