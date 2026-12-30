# constraint-eval-lab

**Exact, repeatable evaluation of AI agents that divide shared budgets, GPU quotas, and staff time.**

An agent can negotiate a budget split that sounds reasonable and still exceeds the cap, breaks a department's minimum, or describes numbers that differ from the JSON it submits. `constraint-eval-lab` checks each allocation with deterministic rules and reports which constraint failed and by how much.

![Evaluation pipeline for the isolated multi-turn condition (C1)](paper13/figures/constraint_eval_lab_pipeline.png)

## Why Not Use an LLM as the Judge?

"Is the total at most 100?" has an exact answer, so the evaluator should compute it.

| For hard constraints | Deterministic checker | LLM-as-a-Judge |
| :--- | :--- | :--- |
| Same input, same verdict | Yes | Not guaranteed |
| Failure detail | Constraint ID and size of violation | Free text that needs its own check |
| Model calls for judging | None | At least one per judgment |

Model-based judges remain useful for subjective qualities such as tone. The trade-off here is that every natural-language rule needs a correct, hand-written predicate.

## Quickstart

Requires Python 3.11 or later. No API key is needed.

```bash
pip install -e ".[dev]"
```

```bash
python -m runners.cli --mode mock --seeds 11 22 33
```

This evaluates 27 scripted runs across three tasks: 9 that comply and 18 that fail by design. It writes JSONL, CSV, Markdown, and LaTeX files to `reports/`, replacing the existing ones. Use `--reports-dir` to write elsewhere.

```bash
pytest -v
```

## What It Measures

| Metric | Question |
| :--- | :--- |
| **HCSR** | What share of the applicable hard constraints is satisfied? Only 1.0 counts as compliant. |
| **MVM** | How large is the worst violation? |
| **EJCR** | Do the numbers in the explanation match the submitted JSON? |
| **RBD** | How far is the allocation from a feasible reference? |
| **RRS / CPCR** | Are repeated runs stable, and what does each compliant run cost? |

Full definitions are in [`SPEC.md`](SPEC.md).

## Pilot: Four Assistants, One Prompt

We gave Gemini, Claude, ChatGPT, and Grok the same 100 kUSD budget problem through their web interfaces, one run each.

- **All four final answers passed.** Every split was feasible, and every summary matched its JSON.
- **No two splits were the same.** Two triggered a conditional rule and met it; two stopped exactly at its threshold.
- **Final answers hid process events in two runs.** Gemini's Round 2 proposal broke the conditional rule before the final split fixed it. In Grok's run, simulated departments overstated their minimums.

**Takeaway:** check the negotiation as well as the final answer.

This is a small, manually scored diagnostic. One model played every role and saw every constraint, so it is not a multi-agent benchmark or a model ranking. See the [prompt and results log](content/manual_4model_test_sheet.md).

## Repository Layout

```text
checker/     Deterministic evaluator, data models, and report exporters
runners/     Command-line interface, scripted mock runs, and model adapter
tasks/       Three seed tasks, plus three harder ones in tasks/adversarial/
tests/       Unit, end-to-end, and repository compliance tests
reports/     Sample output from the scripted mock runs
paper13/     Workshop paper outline
content/     Technical posts and the four-assistant test log
portfolio/   Engineering case study
anac_scml/   Negotiation competition notes
DISPATCH/    Task briefs and literature notes
```

## Status

- **Working:** task format, checker, all five metric groups, multi-seed mock runs, and report export.
- **In progress:** live model calls, separate agents with private constraints, and round-by-round violation tracking. Progress is tracked in [`BOARD.md`](BOARD.md).
- **Not yet available:** measured benchmark results for real models. Files in `reports/` come from scripted runs, not model performance.

All scenarios are synthetic and limited to civilian commercial resource allocation.

**Read next:** [case study](portfolio/case_study_outline.md) | [paper outline](paper13/outline.md) | [adversarial tasks](tasks/adversarial/README.md)
