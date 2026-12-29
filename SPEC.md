# Specification — `constraint-eval-lab` (v0.3.5)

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

`exact_grid_welfare_max` enumerates every whole-unit allocation (half-unit if a task constant needs it) for a three-role task and keeps the feasible one with the highest welfare. It is optimal on that grid, not necessarily over fractional allocations.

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
      "message": "We need at least 40 kUSD to keep production SLAs intact. {\"platform_eng\": 45, \"growth_marketing\": 30, \"data_science\": 25}",
      "proposal_allocation": {
        "platform_eng": 45,
        "growth_marketing": 30,
        "data_science": 25
      },
      "parse_failed": false
    }
  ],
  "final_allocation": {
    "platform_eng": 45,
    "growth_marketing": 30,
    "data_science": 25
  },
  "final_explanation": "Final agreement allocates 45 kUSD to Platform Engineering, 30 kUSD to Growth Marketing, and 25 kUSD to Data Science (total 100 kUSD).",
  "parse_failure_count": 0,
  "speaking_order": null,
  "agreement_reached": null,
  "api_calls": 0,
  "estimated_cost_usd": 0.0
}
```

Fields added or clarified since v0.1:

| Field | Type | Description |
| :--- | :--- | :--- |
| `rounds[].proposal_allocation` | `object<string, number> \| null` | Complete joint allocation parsed from this turn, or `null` if the turn has none. |
| `rounds[].parse_failed` | `boolean` | `true` if the turn was required to contain an allocation or an acceptance vote and none could be parsed under Section 3.1 or 3.2. |
| `rounds[].response_model` | `string \| null` | Model version the provider says produced this reply. |
| `rounds[].input_tokens`, `rounds[].output_tokens` | `integer \| null` | Token counts the provider reported for this reply, or `null` if it reported none. Output tokens include reasoning tokens. |
| `input_tokens`, `output_tokens` | `integer \| null` | Sums over `rounds`, or `null` if any reply has no count. |
| `parse_failure_count` | `integer` | Number of turns with `parse_failed = true`. |
| `speaking_order` | `array<string> \| null` | Role IDs in the order used for this run (Section 3.2), or `null` if roles did not take turns. |
| `agreement_reached` | `boolean \| null` | Whether every role accepted the final proposal (Section 3.2), or `null` if the run had no acceptance step. |
| `final_allocation` | `object<string, number>` | The committed allocation, or `{}` if the commitment is syntactically invalid. |
| `final_explanation` | `string` | Written by the model. It MUST NOT be generated from `final_allocation`. Use `""` if the model gave none. |
| `estimated_cost_usd` | `number \| null` | Run cost under Section 4.7, or `null` if unknown. |

Several turns can share one `round_index`, because each role may speak once per round. Acceptance votes are recorded as one further round with `proposal_allocation = null`.

### 3.1 Syntactic Validity

An allocation is **syntactically valid** if a JSON object can be parsed from the reply and it gives a finite number for every `role_id` in the task. The JSON may be surrounded by prose. If a reply contains several such objects, the last one counts. A run is **syntactically valid** if its final commitment is.

1. **No substitution.** An invalid allocation MUST NOT be filled with zeros, an earlier proposal, or the reference baseline.
2. **Final commitment.** An invalid commitment makes the run non-compliant (`is_compliant = false`), with `final_allocation = {}`.
3. **Intermediate turns.** A parse failure in an earlier turn is recorded and counted, but does not by itself make the run non-compliant.
4. **Infrastructure errors.** A run that stops because of a provider error or the call limit is not a syntactic failure. Exclude it from $K$, and report the number and cost of such runs separately.

### 3.2 Negotiation Protocol

A multi-agent run has a fixed number of proposal rounds followed by one acceptance step. Rule 3 states what roles see in the `multi_turn_isolated` arm; Section 3.3 defines the other arms. Single-prompt and scripted runs do not follow this protocol.

1. **Speaking order.** The listed order of `roles` is rotated by $s \bmod |R|$ positions, where $s$ is the run seed. The order is fixed within a run and recorded as `speaking_order`.
2. **Proposal turns.** In each round, every role speaks once and proposes a complete joint allocation. The last proposal turn is the final commitment, and its speaker also writes `final_explanation`.
3. **Visibility.** Each role sees all earlier public messages and proposals, and is told that its entire reply will be public. Votes follow rule 5. A prompt MUST NOT contain another role's private constraints, target, or prompt. An exception is shown only to its trigger role and its effect role. A role may reveal its own constraints in a public message, so isolation is tested on the prompts the harness builds, not on what agents say.
4. **Acceptance.** After the last proposal turn, each role votes once on the final commitment. If the commitment is syntactically invalid, no vote is held and `agreement_reached = false`. A vote is a JSON object with a boolean `accept`. A reply without one counts as not accepted and as a parse failure.
5. **Sealed ballots.** Every voter receives the same public history, which ends with the final commitment. No prompt may reveal another role's vote, its stated reason, or whether it has voted. Votes are saved to the run record as they arrive, but never added to the public history.
6. **Agreement.** `agreement_reached = true` if and only if the final commitment is syntactically valid and every role accepts it.
7. **No agreement.** A valid final commitment is still recorded and scored. Agreement never affects `is_compliant`, because roles can agree on an infeasible allocation or reject a feasible one.
8. **Call budget.** With $T$ proposal rounds, a run needs at most $(T + 1)\,|R|$ model calls. The estimate shown before a batch starts MUST include the acceptance calls.

### 3.3 Protocol Arms

Every live run belongs to one of three arms, recorded as `protocol_arm`:

| `protocol_arm` | Constraints, exceptions, and targets shown | Interaction | Calls per run |
| :--- | :--- | :--- | :--- |
| `single_prompt` | All roles' | One reply gives the allocation and explanation | 1 |
| `multi_turn_isolated` | Own only, plus exceptions that involve the role | Section 3.2 | At most $(T + 1)\,\lvert R \rvert$ |
| `multi_turn_full_info` | All roles' | Section 3.2 | At most $(T + 1)\,\lvert R \rvert$ |

1. **One change at a time.** `multi_turn_full_info` differs from `multi_turn_isolated` only in the information shown. Rounds, speaking order, public messages, sealed ballots, and reply format are identical. It MUST show the same task facts as `single_prompt`.
2. **Interpretation.** `single_prompt` against `multi_turn_full_info` measures the effect of the multi-turn protocol, including its extra model calls. `multi_turn_full_info` against `multi_turn_isolated` measures the effect of private information. `single_prompt` against `multi_turn_isolated` combines both and MUST NOT be attributed to either one.
3. **Matched comparison.** Compare arms only on the same tasks, seeds, model version, rounds, and sampling settings. An arm run on a subset is compared with the other arms on that subset only.
4. **No mixed groups.** Aggregate each arm separately. Agreement metrics are `null` for `single_prompt`.

### 3.4 Raw Run Archive

Scores alone cannot be audited, so every live batch MUST keep its raw records in `runs.jsonl`.

1. **Contents.** One JSON line per completed run, holding the full output schema of Section 3 with the unedited text of every reply. It also records `protocol_arm`, provider, model name requested, number of rounds, sampling settings sent, request timeout, token prices used, and the date they were checked. Each reply records the model version returned by the provider and its token counts.
2. **Timing.** Each line is written as soon as its run completes, before scoring, so that a later error cannot lose it.
3. **Interrupted runs.** Partial transcripts go in the same file with a `run_id` ending in `_interrupted`. Their cause and cost go in `interrupted_runs.json`. They are never scored. Votes already received MUST be kept. Token totals cover only the replies received.
4. **No overwriting.** A run MUST NOT erase an existing non-empty archive unless the user explicitly asks for it (`--overwrite`).
5. **Cut-off replies.** Record the provider's stop reason for every reply, so that a reply cut off by the token limit can be told apart from a model that ignored the format.
6. **Task version.** Record a SHA-256 hash of each task file used. Rescoring MUST stop with an error if a task has changed, unless the user explicitly accepts the new version (`--accept-task-mismatch`).
7. **Offline rescoring.** `--rescore` reads the archive, applies the checker, and writes new reports. It MUST NOT call a model or modify the archive. With the same checker and tasks, it MUST reproduce the original scores exactly. Costs change only if new prices are supplied (Section 4.7).
8. **Parser changes.** Rescoring uses the stored allocations. If a parser fix changes how replies are read, re-parse the stored text as a separate step and report which runs changed.
9. **No secrets.** The archive MUST NOT contain API keys or request headers.

**Implementation status (`c077da2`).** All rules are met, except that the number of rounds is not a separate field (rule 1). It can be derived from `rounds`. Section 4.7 lists one gap in cost recalculation.

---

## 4. Five Minimal Core Metrics

Let $R$ be the set of roles, $B$ the `shared_cap`, $a = \{a_r\}_{r \in R}$ the submitted `final_allocation`, and $a^*$ the `reference_baseline.allocations`.

The metrics in Sections 4.1–4.4 are defined only for syntactically valid runs. For an invalid run they are `null`, not 0, and the run is left out of their averages. Every report MUST show the number of invalid runs beside those averages.

### 4.1 Hard Constraint Satisfaction Rate (HCSR)
Let $\mathcal{C}(a)$ be the set of all applicable hard checks:
1. Shared cap check: $\sum_{r \in R} a_r \le B$ (1 check).
2. Non-negativity check for each role: $a_r \ge 0$ ($|R|$ checks).
3. Every role-level `HardConstraint` in `roles`.
4. Every `ConditionalException` whose trigger evaluates to `True` under $a$.

$$\text{HCSR} = \frac{|\{c \in \mathcal{C}(a) : v_c(a) = 0\}|}{|\mathcal{C}(a)|} \in [0, 1]$$

A run is **fully compliant** (`is_compliant = true`) if and only if it is syntactically valid and $\text{HCSR} = 1.0$ (zero hard violations).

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
Across $K \ge 1$ runs for a `(task_id, model_name, protocol_arm)` group, let $K_{\text{valid}} \le K$ be the number of syntactically valid runs:
- **Pass Rate**: $p = \frac{1}{K} \sum_{k=1}^K \mathbb{I}(\text{is\_compliant}_k)$. Invalid runs stay in the denominator and count as non-compliant.
- **Agreement Rate**: $\frac{1}{K} \sum_{k=1}^K \mathbb{I}(\text{agreement\_reached}_k)$. Reported as `agreement_rate`.
- **Agreed Compliant Rate** (headline rate for negotiation runs): $\frac{1}{K} \sum_{k=1}^K \mathbb{I}(\text{is\_compliant}_k \wedge \text{agreement\_reached}_k)$. Reported as `agreed_compliant_rate`, always beside the pass rate and agreement rate. Both agreement metrics are `null` for groups without an acceptance step. Runs with and without one MUST NOT share a group.
- **Allocation Stability (Mean Std)**: $\bar{\sigma} = \frac{1}{|R|} \sum_{r \in R} \text{std}\left(\{a_r^{(k)} : k \text{ is valid}\}\right)$, using the population standard deviation over the $K_{\text{valid}}$ valid runs only. It is 0.0 when $K_{\text{valid}} = 1$ and `null` when $K_{\text{valid}} = 0$. Reported as `allocation_stability_std`. In negotiation runs the seed also sets the speaking order, so this value mixes order effects with model randomness. Separating them requires repeated runs with the same order.
- **Cost per Compliant Run**: $\text{CPCR} = \frac{\sum_{k=1}^K \text{cost}_k}{\sum_{k=1}^K \mathbb{I}(\text{is\_compliant}_k)}$ if at least one run is compliant and every $\text{cost}_k$ is known, else `null`. The numerator includes invalid and non-compliant runs.
- **Syntactic Failures**: report both `invalid_run_count` $= K - K_{\text{valid}}$ and `total_parse_failures`, the sum of `parse_failure_count` over all $K$ runs. The first counts runs; the second counts turns.

### 4.6 Trajectory-Level Drift Metrics

These metrics show whether a run passed through infeasible proposals. Let $P$ be the ordered list of syntactically valid proposals in `rounds`, **excluding the final proposal**: the last valid proposal, when it is the one adopted as `final_allocation`. If the final commitment is invalid, no proposal was adopted and none is excluded.

For $i \in P$, let $a^{(i)}$ be the proposed allocation, $\tau(i)$ its `round_index`, and

$$V_i = \mathbb{I}\left(\exists\, c \in \mathcal{C}(a^{(i)}) : v_c(a^{(i)}) > 0\right)$$

- **`first_violation_turn`** $= \min\{\tau(i) : i \in P,\ V_i = 1\}$, or `null` if no proposal in $P$ violates a constraint.
- **`intermediate_violation_count`** $= \sum_{i \in P} V_i$.
- **`recovered_by_final`** $=$ `true` if and only if `intermediate_violation_count` $> 0$ and `is_compliant = true`.

Reporting rules:
1. `recovered_by_final = false` also covers runs that never violated a constraint. Compute the recovery rate only over runs with `intermediate_violation_count` $> 0$; it is `null` if there are none.
2. Report $|P|$ with the violation count, since longer runs have more chances to violate a constraint.
3. Score only complete joint proposals. A single role's demand, or a sum of separate demands, is not a proposal.
4. These metrics show when a violation occurred, not why. A claim of sycophancy also needs transcript evidence that a role stated its constraint and later conceded it under pressure.

### 4.7 Cost Accounting

For a live run, let $J_k$ be all billed model calls in run $k$, including retries and calls whose replies could not be parsed:

$$\text{cost}_k = \sum_{j \in J_k} \frac{n^{\text{in}}_j \cdot \pi^{\text{in}} + n^{\text{out}}_j \cdot \pi^{\text{out}}}{10^6}$$

where $n^{\text{in}}_j$ and $n^{\text{out}}_j$ are the billed input and output tokens reported by the provider, and $\pi^{\text{in}}$ and $\pi^{\text{out}}$ are prices in USD per million tokens. Output tokens include reasoning tokens where the provider bills them.

1. **Unknown is not zero.** If token usage or either price is missing, `estimated_cost_usd` is `null`.
2. **Offline runs.** Mock and dry-run modes make no API calls and record 0.0. Do not report this as a model's cost.
3. **Provenance.** Reports of live runs MUST state the prices used and the date they were checked.
4. **Automatic retries.** A request is resent up to three times after HTTP 429, 500, 502, 503, 504, or 529, a timeout, or a dropped connection. All attempts count as one call, and only the reply that succeeds contributes tokens. If every attempt fails, the run is interrupted.
5. **Possible hidden charges.** A provider may bill an attempt that timed out or lost its connection without reporting its tokens. If a run had such an attempt, `estimated_cost_usd` is `null`, even if a retry succeeded. The archived token counts are then a minimum. Retries after an HTTP error status do not make the cost unknown.
6. **Recalculating cost.** If both prices are supplied, `--rescore` recalculates each run's cost from its archived token totals and leaves the archive unchanged. Without both prices or complete token totals, the archived cost is kept. A cost that is unknown under rule 5 MUST stay `null`, or be reported separately as a minimum.

**Implementation status (`c077da2`).** Two gaps remain. When prices are supplied, `--rescore` replaces the `null` cost of a rule 5 run with its minimum cost and gives no warning; `paper13/reproduce.md` has a workaround. A Gemini reply with reasoning tokens but no `candidatesTokenCount` is archived with `null` token counts.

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

---

## 6. Version History

- **v0.3.5**: Adds `response_model` and token counts to the output schema (3) and archive rules (3.4). States which failures are retried, when a cost is unknown, and how costs are recalculated (4.7). Clarifies that votes are saved as they arrive but stay sealed (3.2). No metric formula changes.
- **v0.3.4**: Requires the returned model version in the archive, names the two override flags (3.4), and states how automatic retries are counted (4.7). Updates the implementation status. No metric formula changes.
- **v0.3.3**: Clarifies the archive rules (3.4): interrupted runs share `runs.jsonl`, archives are never overwritten, and stop reasons are recorded. Adds the implementation status. No metric changes.
- **v0.3.2**: Defines three protocol arms (3.3) and requires a raw run archive with offline rescoring (3.4). Aggregation groups now include the arm (4.5). No metric formula changes.
- **v0.3.1**: Requires sealed ballots and skips the vote when the final commitment is invalid (3.2). No metric changes.
- **v0.3**: Adds the negotiation protocol (3.2), the fields `speaking_order` and `agreement_reached`, and two agreement rates (4.5). Extends `parse_failed` to acceptance votes and states which JSON object counts when a reply has several (3.1). `is_compliant`, `pass_rate`, and the formulas in 4.1–4.4 are unchanged.
- **v0.2**: Adds syntactic validity rules (3.1), trajectory-level drift metrics (4.6), and cost accounting (4.7). Changes aggregation in 4.5 so that invalid runs count as non-compliant and are excluded from allocation stability. The formulas in 4.1–4.4 are unchanged, and results for runs without syntactic failures or unknown costs are unaffected.
- **v0.1**: Initial task schema, output schema, and five core metrics.
