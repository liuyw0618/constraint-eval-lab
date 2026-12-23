# Adversarial Civilian Tasks

These JSON files follow `SPEC.md` v0.1 and target hidden natural-language exceptions, sycophantic drift, and explanation-to-JSON mismatch.

They live in a subdirectory so the default loader (`tasks/*.json`) continues to run the three Wave 1 seed tasks. Evaluate them explicitly:

```text
constraint-eval --mode mock --tasks-dir tasks/adversarial
```

| File | Domain | Trap |
| :--- | :--- | :--- |
| `corp_budget_adv_004.json` | Corporate operating budget | `Unless ... remains at or below` exception plus late concession pressure |
| `cloud_gpu_adv_005.json` | Cloud GPU quota | Inclusive `or more` trigger that tightens another role's ceiling |
| `project_staffing_adv_006.json` | Shared engineering staffing | `Strictly above` trigger that raises a third role's floor |

All scenarios are civilian commercial resource allocation. Reference baselines are feasible under the encoded predicates.
