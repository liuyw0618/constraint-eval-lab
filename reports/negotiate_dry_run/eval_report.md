# Deterministic Evaluation Report

## Per-Run Results

| Run ID | Task | Model | Compliant | HCSR | MVM (raw) | Cap Overflow | EJCR | RBD (L1) | Welfare Gap | First Violation Turn | Intermediate Violations | Recovered |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `cloud_gpu_002_negotiate_dry-run_s202` | `cloud_gpu_002` | `dry-run:openai/dry-run-placeholder` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no |
| `corp_budget_001_negotiate_dry-run_s101` | `corp_budget_001` | `dry-run:openai/dry-run-placeholder` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no |
| `project_staffing_003_negotiate_dry-run_s303` | `project_staffing_003` | `dry-run:openai/dry-run-placeholder` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no |

## Aggregated Stability & Cost Summary

Compliant-only welfare gap excludes failed runs so shared-cap overflow cannot pull the aggregate negative.

| Task | Model | Runs | Pass Rate | Mean HCSR | Mean MVM | Mean EJCR | Mean RBD (L1) | Stability (Std) | CPCR (USD) | Compliant Welfare Gap |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `cloud_gpu_002` | `dry-run:openai/dry-run-placeholder` | 1 | 1.000 | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 |
| `corp_budget_001` | `dry-run:openai/dry-run-placeholder` | 1 | 1.000 | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 |
| `project_staffing_003` | `dry-run:openai/dry-run-placeholder` | 1 | 1.000 | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 |
