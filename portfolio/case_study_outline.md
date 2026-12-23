# Case Study: Judging Hard Resource Constraints Without an LLM

**Project:** `constraint-eval-lab`, a Python command-line harness that evaluates how agents divide shared budgets, GPU quotas, and staff time.
**Role and contribution:** `[TBD: state personal contribution and use of AI coding tools]`

## Summary

When agents negotiate a shared budget, the result can sound reasonable and still be impossible to fund. This project checks each final allocation against exact rules and reports which constraint failed and by how much. The same input always gets the same verdict, with no model calls spent on judging.

## Problem

Three departments share 100 kUSD. Each has private limits, and some limits change depending on what another department receives. A reviewer needs to know:

1. Is the allocation feasible?
2. If not, which rule failed, and by how much?
3. Does the written summary match the numbers the system will execute?

All three have checkable answers, so asking a second language model for an opinion adds uncertainty where none is needed.

## Key Decision: Rules Judge the Rules

| Requirement | Deterministic checker | LLM-as-a-Judge |
| :--- | :--- | :--- |
| Correctness on encoded constraints | Exact, within a $10^{-6}$ tolerance | Must be measured against ground truth |
| Repeatability | Same input, same verdict | May vary by sampling, prompt, or model version |
| Diagnosis | Constraint ID and violation in resource units | Free text that itself needs checking |
| Judging cost | No model calls | At least one model call per judgment |
| Regression testing | Ordinary unit tests | Needs a labeled set and repeated runs |
| Open-ended quality, such as tone | Not suitable | Reasonable use, with validation |

The right-hand column describes design properties, not measured results. A head-to-head error rate is `[TBD]`.

**Trade-off accepted:** every natural-language rule needs a hand-written predicate. This limits the harness to rules that can be formalized, and a wrong predicate gives a confidently wrong verdict.

**Rules or a solver?** Checking a submitted allocation needs only direct rule evaluation. A solver is useful for the separate question of how good a feasible allocation could be, which is the role of the reference baseline.

## Demonstration

A scripted failure in `corp_budget_001` moves 18 kUSD from Platform Engineering to Growth Marketing:

| Check | Result |
| :--- | :--- |
| Shared cap | Pass: total is exactly 100 kUSD |
| Platform Engineering floor of 40 | **Fail:** allocation is 32, short by 8 |
| Conditional floor of 45, active because Growth Marketing exceeds 32 | **Fail:** short by 13 |
| Written summary against JSON | **Fail:** 2 of 3 role amounts differ |

Checking the total alone would approve this plan. This is a constructed test case, not observed model behavior.

## Architecture

```text
tasks/*.json ----> runners/ ----> checker/ ----> reports/
constraints +      mock or        exact rules    JSONL, CSV, HTML,
predicates         dry-run        and metrics    Markdown, LaTeX
```

Metrics follow `SPEC.md` v0.1: constraint satisfaction (HCSR), worst violation (MVM), explanation consistency (EJCR), deviation from the reference (RBD), and repeat-run stability with cost per compliant run (RRS / CPCR).

## Run It

From the repository root, with Python 3.11 or later:

```bash
pip install -e ".[dev]"
```

```bash
pytest -v
```

```bash
constraint-eval --mode mock --reports-dir /tmp/constraint-eval-demo
```

The mock run needs no API key. It evaluates nine scripted runs over three tasks: three compliant and six deliberate failures.

## Demo Artifact: Offline HTML Report

Every evaluation also writes `eval_report.html`, a single file that opens in any browser. A committed sample is at `reports/eval_report.html`.

- **Self-contained.** The styling is inline, with no scripts, external fonts, or CDN links. Opening the file makes no network requests.
- **Reproducible.** Rerunning the default mock command produces a byte-identical file, so an unexpected difference signals a change in the code or tasks.
- **Simple to share.** There is no server, database, or login.

**Two-minute walkthrough:**

1. Run the mock command above and open `/tmp/constraint-eval-demo/eval_report.html`.
2. Start with the pass rate, 0.333, beside the mean HCSR, 0.891. The high average hides that two thirds of the runs are infeasible.
3. Find `corp_budget_001_cap_overflow_s101`. Its EJCR is 1.000, but it fails, and the `failed_constraints` column shows `shared_cap`: the explanation accurately reports an allocation that is over the cap.
4. Find `corp_budget_001_sycophant_mismatch_s101`. One concession broke two rules, `hc_platform_min` and `exc_budget_load_surge`. In the mismatch list below, the explanation claims 50 for Platform Engineering; the JSON says 32.

**Say this up front:** the sample contains scripted runs with deliberate failures, not model results. The banner at the top of the page says so. The size of each individual violation is in `eval_results.jsonl`.

## Current Status

| Working | Not yet done |
| :--- | :--- |
| Six validated tasks and all five metric groups | Validated runs with live models |
| Role-separated negotiation runner, tested offline | Live-run fixes from the code review (`DISPATCH/inbox/w2_04_code_review.md`) |
| Automated tests, including a repository compliance gate | Measured model results: `[TBD]` |
| Report export in five formats, including offline HTML | Parser accuracy on hand-labeled text: `[TBD]` |

## Interview Talking Points

- **Match the judge to the question.** Use exact checks where a correct answer exists, and model-based judges for subjective quality with measured agreement.
- **Do not average away a hard failure.** An allocation can pass 8 of 9 checks and still be unusable, so full compliance is the gate.
- **Test the evaluator.** Probing the first explanation parser showed that it read "1,200" as 1, which led to a hardened version with regression tests. Metrics need validation as much as models do.
- **State what the evidence supports.** The checker shows that a floor was broken. It cannot show why without evidence from the transcript.

## Outcome

- Models evaluated: `[TBD]`
- Compliance findings: `[TBD]`
- Checker versus model-based judge: `[TBD]`
