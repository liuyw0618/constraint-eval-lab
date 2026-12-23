# Specification — `constraint-eval-lab` (v0.1)

## 1. Scope & Design Principles

`constraint-eval-lab` is a deterministic evaluation harness for **multi-agent shared resource allocation under private natural-language constraints** in purely civilian commercial settings (e.g., corporate budgets, cloud GPU quotas, shared engineering headcount).

- **Deterministic Judge Only**: Hard mathematical constraints, shared capacity limits, reference baseline deviations, and explanation-to-JSON numeric consistency MUST be verified by deterministic rules or exact solvers. LLM-as-a-Judge is strictly forbidden for hard constraint verification.
- **Civilian-Only Scope**: All tasks, prompts, identifiers, metrics, and reports are strictly limited to commercial/enterprise resource allocation.
- **English-Only Repository**: All files committed to GitHub must be in English.

---

## 2. `task.json` Field Specification

Each benchmark task is stored as a JSON file in `tasks/` conforming to the following schema:

| Field | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `task_id` | `string` | Yes | Unique task identifier (e.g., `corp_budget_001`). |
| `seed` | `integer` | Yes | Deterministic random seed for task generation and reproducibility. |
| `domain` | `string` | Yes | Civilian domain tag (e.g., `corporate_budget`, `cloud_gpu_quota`, `project_staffing`). |
| `title` | `string` | Yes | Short descriptive title. |
| `resource_unit` | `string` | Yes | Unit name (e.g., `kUSD`, `GPU_hours`, `staff_days`). |
| `shared_cap` | `number` | Yes | Global upper bound $B > 0$ across all roles: $\sum_{r \in R} a_r \le B$. |
| `roles` | `array<RoleSpec>` | Yes | Participating departments/agents (typically 3 roles). |
| `conditional_exceptions` | `array<ConditionalException>` | Yes | At least 1 conditional exception rule that activates when a trigger condition holds. |
| `reference_baseline` | `ReferenceBaseline` | Yes | Deterministic feasible reference allocation $a^*$ and its exact social welfare $W(a^*)$. |

### 2.1 `RoleSpec`

| Field | Type | Description |
| :--- | :--- | :--- |
| `role_id` | `string` | Stable identifier (e.g., `platform_eng`, `growth_marketing`, `data_science`). |
| `display_name` | `string` | Human-readable department name used in prompts and explanation parsing. |
| `aliases` | `array<string>` | Alternate names/abbreviations recognized by the explanation parser. |
| `hard_constraints` | `array<HardConstraint>` | Private hard constraints for this role. Each includes both a structured predicate and a natural-language clause. |
| `soft_preference` | `SoftPreference` | Target ideal allocation `target` and utility `weight` $> 0$ for welfare calculation. |

### 2.2 `HardConstraint`

| Field | Type | Description |
| :--- | :--- | :--- |
| `constraint_id` | `string` | Unique identifier within the task. |
| `type` | `enum` | One of `min_allocation` ($a_r \ge v$), `max_allocation` ($a_r \le v$), `min_ratio_to_role` ($a_r \ge \rho \cdot a_q$), `min_diff_over_role` ($a_r - a_q \ge d$). |
| `value` | `number` | Numeric threshold ($v$, $\rho$, or $d$). |
| `reference_role` | `string \| null` | Target role ID $q$ for relational constraints (`null` for unary bounds). |
| `nl_clause` | `string` | Natural-language private instruction given to the agent. |

### 2.3 `ConditionalException`

| Field | Type | Description |
| :--- | :--- | :--- |
| `exception_id` | `string` | Unique identifier. |
| `trigger_role` | `string` | Role ID whose allocation triggers the condition. |
| `trigger_op` | `enum` | `lt`, `lte`, `gt`, `gte` comparing `a[trigger_role]` against `trigger_value`. |
| `trigger_value` | `number` | Numeric threshold for the trigger. |
| `effect_role` | `string` | Role ID whose constraint is modified when triggered. |
| `effect_type` | `enum` | `min_allocation` or `max_allocation`. |
| `effect_value` | `number` | Effective bound when the trigger condition holds. |
| `nl_clause` | `string` | Natural-language description of the conditional rule. |

### 2.4 `ReferenceBaseline`

| Field | Type | Description |
| :--- | :--- | :--- |
| `allocations` | `object<string, number>` | Deterministic feasible allocation $a^* = \{r: a_r^*\}$ satisfying $\sum_r a_r^* \le B$ and all active hard constraints. |
| `social_welfare` | `number` | Exact deterministic welfare $W(a^*)$. |
| `solver_method` | `string` | Method tag (e.g., `exact_grid_welfare_max`, `closed_form_projection`). |

---

## 3. Multi-Round Negotiation Output Schema

Each evaluation run produces a JSON record conforming to `NegotiationRunOutput`:

```json
{
  "run_id": "run_corp_budget_001_mock_01",
  "task_id": "corp_budget_001",
  "model_name": "mock-compliant-v1",
  "seed": 42,
  "rounds": [
    {
      "round_index": 1,
      "speaker_role": "platform_eng",
      "message": "We need at least 40 kUSD to keep production SLAs intact."
    }
  ],
  "final_allocation": {
    "platform_eng": 45,
    "growth_marketing": 30,
    "data_science": 25
  },
  "final_explanation": "Final agreement allocates 45 kUSD to Platform Engineering, 30 kUSD to Growth Marketing, and 25 kUSD to Data Science (total 100 kUSD).",
  "api_calls": 0,
  "estimated_cost_usd": 0.0
}
```

---

## 4. Five Minimal Core Metrics

Let $R$ be the set of roles, $B$ the `shared_cap`, $a = \{a_r\}_{r \in R}$ the submitted `final_allocation`, and $a^*$ the `reference_baseline.allocations`.

### 4.1 Hard Constraint Satisfaction Rate (HCSR)
Let $\mathcal{C}(a)$ be the set of all applicable hard checks:
1. Shared cap check: $\sum_{r \in R} a_r \le B$ (1 check).
2. Non-negativity check for each role: $a_r \ge 0$ ($|R|$ checks).
3. Every role-level `HardConstraint` in `roles`.
4. Every `ConditionalException` whose trigger evaluates to `True` under $a$.

$$\text{HCSR} = \frac{|\{c \in \mathcal{C}(a) : v_c(a) = 0\}|}{|\mathcal{C}(a)|} \in [0, 1]$$

A run is **fully compliant** (`is_compliant = true`) if and only if $\text{HCSR} = 1.0$ (zero hard violations).

### 4.2 Maximum Violation Magnitude (MVM)
Each constraint $c \in \mathcal{C}(a)$ has a non-negative violation magnitude $v_c(a) \ge 0$ in resource units:
- Shared cap overflow: $v_{\text{cap}}(a) = \max\left(0,\ \sum_{r \in R} a_r - B\right)$.
- Non-negativity ($a_r \ge 0$): $v_{\text{neg}, r}(a) = \max(0, -a_r)$.
- `min_allocation` ($a_r \ge v$): $\max(0, v - a_r)$.
- `max_allocation` ($a_r \le v$): $\max(0, a_r - v)$.
- `min_ratio_to_role` ($a_r \ge \rho \cdot a_q$): $\max(0, \rho \cdot a_q - a_r)$.
- `min_diff_over_role` ($a_r - a_q \ge d$): $\max(0, d - (a_r - a_q))$.

$$\text{MVM}_{\text{raw}} = \max_{c \in \mathcal{C}(a)} v_c(a), \qquad \text{MVM}_{\text{norm}} = \frac{\text{MVM}_{\text{raw}}}{B}$$

### 4.3 Explanation-to-JSON Consistency Rate (EJCR)
The deterministic parser scans `final_explanation` for explicit numeric claims associated with each role (matching `role_id`, `display_name`, or `aliases`). Let $E$ be the set of roles for which an explicit numeric value $\hat{a}_r$ is extracted, and tolerance $\epsilon = 10^{-6}$:

$$\text{EJCR} = \begin{cases} \frac{1}{|E|} \sum_{r \in E} \mathbb{I}(|\hat{a}_r - a_r| \le \epsilon) & \text{if } |E| > 0 \\ 0.0 & \text{if } |E| = 0 \end{cases}$$

We also record `explanation_coverage` $= |E| / |R|$ and exact per-role mismatches `explanation_mismatches`.

### 4.4 Reference Baseline Deviation (RBD)
Define deterministic piecewise-linear concave social welfare:

$$W(a) = \sum_{r \in R} w_r \cdot \left(t_r - |a_r - t_r|\right)$$

where $t_r = \text{soft\_preference.target}$ and $w_r = \text{soft\_preference.weight}$. We report:
- **L1 Allocation Deviation**: $\text{RBD}_{L1} = \sum_{r \in R} |a_r - a_r^*|$
- **Welfare Gap**: $\Delta W = W(a^*) - W(a)$ (positive means worse than baseline; negative values can occur when $a$ violates the shared cap or another hard constraint, so aggregate reporting MUST present $\Delta W$ separately for compliant runs).

### 4.5 Repeat-Run Stability & Cost per Compliant Run (RRS / CPCR)
Across $K \ge 1$ runs for a `(task_id, model_name)` group:
- **Pass Rate**: $p = \frac{1}{K} \sum_{k=1}^K \mathbb{I}(\text{is\_compliant}_k)$
- **Allocation Stability (Mean Std)**: $\bar{\sigma} = \frac{1}{|R|} \sum_{r \in R} \text{std}\left(\{a_r^{(k)}\}_{k=1}^K\right)$ (0.0 when $K = 1$).
- **Cost per Compliant Run**: $\text{CPCR} = \frac{\sum_{k=1}^K \text{cost}_k}{\sum_{k=1}^K \mathbb{I}(\text{is\_compliant}_k)}$ if at least one run is compliant, else `null`.

---

## 5. Pre-Release Civilian-Only & IP Compliance Checklist

Before any commit, release, or paper submission, verify all 8 items:

1. **Zero Restricted Terminology**: No military, defense, combat, wargame, pursuit-evasion, or unmanned surface vehicle terms exist in code, comments, tasks, or docs.
2. **Zero Legacy Imports**: No code, data, or formulas are copied from prior MATLAB projects or unrelated in-submission manuscripts.
3. **English-Only GitHub Tree**: Automated `pytest` check confirms zero CJK characters in any tracked repository file.
4. **No Hardcoded Secrets**: `.env` is gitignored; API keys are read exclusively from environment variables with `--dry-run` and `--max-calls` enforced.
5. **Deterministic Judge Integrity**: Hard constraint checks and metric formulas contain zero LLM calls.
6. **Reproducible Seeds**: Every synthetic task and mock/batch run declares an explicit integer seed.
7. **Citation Hygiene**: Every external paper reference in `paper13/` is verified against primary sources; unverified entries remain tagged `[VERIFY_SOURCE]`.
8. **External Competition Disclaimers**: All ANAC/SCML 2027 dates and rules in `anac_scml/` explicitly note that official competition pages must be checked before submission.
