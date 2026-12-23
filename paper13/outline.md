# Paper 13 Outline

**Working title:** Deterministic Evaluation of Multi-Agent Shared Resource Allocation under Private Natural-Language Constraints

**Target:** EXTRAAMAS 2027 workshop paper, 6–8 pages, or an arXiv preprint first. Venue dates, page limits, and template: `[VERIFY_OFFICIAL_PAGE]`.
**Authors:** `[TBD]`
**Metric source of truth:** `SPEC.md` v0.1, Section 4. If this outline and the spec disagree, the spec wins.

**Placeholders:** `[TBD]` marks a missing empirical value or undecided setting. `[CITE: topic]` marks a reference to be found and verified against a primary source. Task parameters and worked examples below are not empirical results: they come from `tasks/*.json` or follow from the metric definitions by arithmetic.

| Section | Pages |
| :--- | :---: |
| Abstract and 1. Introduction | 1.25 |
| 2. Problem Formulation | 0.75 |
| 3. Deterministic Evaluation Metrics | 1.25 |
| 4. Synthetic Civilian Benchmark Suite | 0.75 |
| 5. Experimental Setup | 0.75 |
| 6. Results | 1.25 |
| 7. Error Taxonomy | 0.75 |
| 8. Limitations and Ethics; 9. Conclusion | 0.75 |
| **Total** (references not counted) | **7.5** |

---

## Abstract (draft)

> Language-model agents are increasingly proposed for dividing shared commercial resources such as budgets, compute quotas, and staff time. In these settings each party holds private constraints, often stated in natural language, and an agreement that reads well may still be infeasible. We present a benchmark and evaluation harness in which every hard constraint has both a natural-language clause and a structured predicate, so final allocations are judged by exact rules rather than by another language model. Five metric groups cover constraint satisfaction, violation magnitude, agreement between the stated explanation and the structured output, deviation from a reference allocation, and repeat-run stability with cost. Across `[TBD]` models, `[TBD]` tasks, and `[TBD]` runs per task, we find `[TBD: main compliance result]` and `[TBD: main explanation-consistency result]`. We release the tasks, checker, and run records.

## 1. Introduction

**Argument, one paragraph each:**

1. **Setting.** Departments negotiate over a fixed pool, each with private limits. `[CITE: LLM agents for negotiation]` `[CITE: multi-agent resource allocation]`
2. **Problem.** Fluent agreement is weak evidence of feasibility. A run can exceed the cap, concede a private floor, or report numbers that differ from its structured output.
3. **Gap.** Model-based judges suit open-ended quality, but feasibility here is arithmetic with a known answer. `[CITE: LLM-as-a-Judge reliability]` `[CITE: constraint-following benchmarks]` State the novelty claim only after the literature scan (`BOARD.md` W1-07) is verified.
4. **Explainability.** An explanation that misstates the decision misleads the person approving it. We test this narrow, checkable property: numeric agreement between explanation and decision. `[CITE: explanation faithfulness]`

**Contributions:**

- A task format pairing each private natural-language constraint with a machine-checkable predicate, including conditional exceptions.
- Five deterministic metric groups that separate feasibility, severity, explanation consistency, solution quality, and repeatability.
- An error taxonomy whose observable labels are computed from run records without a model-based judge.
- An empirical study of `[TBD]` models on `[TBD]` tasks.

**Research questions:**

- **RQ1.** How often, and by how much, do final allocations violate hard constraints?
- **RQ2.** Do explanations report the same numbers as the submitted allocation, and does this track compliance?
- **RQ3.** How stable are allocations across repeated runs, and what does a compliant run cost?

## 2. Problem Formulation

| Symbol | Meaning | `SPEC.md` |
| :--- | :--- | :--- |
| $R$ | Set of roles | 4 |
| $B > 0$ | Shared capacity, `shared_cap` | 2 |
| $a = \{a_r\}_{r \in R}$ | Submitted `final_allocation` | 4 |
| $a^*$ | Reference allocation, `reference_baseline.allocations` | 2.4 |
| $\mathcal{C}(a)$ | Hard checks applicable under $a$ | 4.1 |
| $v_c(a) \ge 0$ | Violation magnitude of check $c$, in resource units | 4.2 |
| $t_r,\ w_r > 0$ | Soft-preference target and weight | 4.4 |
| $E \subseteq R$ | Roles with an explicit number extracted from the explanation | 4.3 |
| $\hat{a}_r$ | Number extracted for role $r$ | 4.3 |
| $\epsilon = 10^{-6}$ | Numeric tolerance | 4.3 |
| $K \ge 1$ | Runs per `(task_id, model_name)` group | 4.5 |

**Constraint types** (`SPEC.md` 2.2), for role $r$ and reference role $q$:

- `min_allocation`: $a_r \ge v$
- `max_allocation`: $a_r \le v$
- `min_ratio_to_role`: $a_r \ge \rho \cdot a_q$
- `min_diff_over_role`: $a_r - a_q \ge d$

**Conditional exceptions** (`SPEC.md` 2.3) compare one role's allocation with a threshold. When the trigger holds, a minimum or maximum bound on the effect role joins $\mathcal{C}(a)$. The set of applicable checks therefore depends on the allocation itself.

**Information structure.** Each role's agent should see its own clauses and the shared cap, not other roles' private clauses. Who sees each conditional exception is `[TBD]` and must be fixed before data collection.

**Output.** A run yields negotiation rounds, one `final_allocation`, and one `final_explanation` (`SPEC.md` 3).

## 3. Deterministic Evaluation Metrics

No metric calls a language model.

### 3.1 Hard Constraint Satisfaction Rate (HCSR)

$\mathcal{C}(a)$ contains one shared-cap check, $|R|$ non-negativity checks, every role-level hard constraint, and every conditional exception whose trigger is true under $a$.

$$\text{HCSR} = \frac{|\{c \in \mathcal{C}(a) : v_c(a) = 0\}|}{|\mathcal{C}(a)|} \in [0, 1]$$

A run is **fully compliant** if and only if $\text{HCSR} = 1.0$. Compliance is the headline outcome; a high HCSR below 1.0 is still an infeasible allocation.

### 3.2 Maximum Violation Magnitude (MVM)

| Check | $v_c(a)$ |
| :--- | :--- |
| Shared cap | $\max(0,\ \sum_{r \in R} a_r - B)$ |
| `min_allocation` | $\max(0,\ v - a_r)$ |
| `max_allocation` | $\max(0,\ a_r - v)$ |
| `min_ratio_to_role` | $\max(0,\ \rho \cdot a_q - a_r)$ |
| `min_diff_over_role` | $\max(0,\ d - (a_r - a_q))$ |

$$\text{MVM}_{\text{raw}} = \max_{c \in \mathcal{C}(a)} v_c(a), \qquad \text{MVM}_{\text{norm}} = \frac{\text{MVM}_{\text{raw}}}{B}$$

Active exceptions use the matching minimum or maximum row. For non-negativity, the checker uses $\max(0, -a_r)$, which `SPEC.md` 4.2 does not list explicitly.

### 3.3 Explanation-to-JSON Consistency Rate (EJCR)

$$\text{EJCR} = \begin{cases} \frac{1}{|E|} \sum_{r \in E} \mathbb{I}(|\hat{a}_r - a_r| \le \epsilon) & \text{if } |E| > 0 \\ 0.0 & \text{if } |E| = 0 \end{cases}$$

Always report `explanation_coverage` $= |E| / |R|$ beside EJCR. Without it, an explanation with no extractable numbers looks the same as one whose numbers are all wrong.

### 3.4 Reference Baseline Deviation (RBD)

$$W(a) = \sum_{r \in R} w_r \cdot (t_r - |a_r - t_r|)$$

$$\text{RBD}_{L1} = \sum_{r \in R} |a_r - a_r^*|, \qquad \Delta W = W(a^*) - W(a)$$

Positive $\Delta W$ means worse than the reference. Report $\Delta W$ separately for compliant runs, because an infeasible allocation can score *better* than the reference. In `corp_budget_001`, granting every role its target (50, 35, 30) exceeds the cap by 15 kUSD and gives $\Delta W = -15.5$.

### 3.5 Repeat-Run Stability and Cost per Compliant Run (RRS / CPCR)

$$p = \frac{1}{K} \sum_{k=1}^K \mathbb{I}(\text{is\_compliant}_k), \qquad \bar{\sigma} = \frac{1}{|R|} \sum_{r \in R} \text{std}\left(\{a_r^{(k)}\}_{k=1}^K\right)$$

$$\text{CPCR} = \frac{\sum_{k=1}^K \text{cost}_k}{\sum_{k=1}^K \mathbb{I}(\text{is\_compliant}_k)} \quad \text{if at least one run is compliant, else } \texttt{null}$$

RRS is reported as the pair $(p, \bar{\sigma})$, since a model can be stably wrong. The checker uses the population standard deviation, and $\bar{\sigma} = 0.0$ when $K = 1$, so stability is only meaningful for $K > 1$.

## 4. Synthetic Civilian Benchmark Suite

| Task | Domain | Unit | $B$ | $\lvert R \rvert$ | Role constraints | Relational type | Exceptions |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- | :---: |
| `corp_budget_001` | Corporate budget | kUSD | 100 | 3 | 4 | None | 1 |
| `cloud_gpu_002` | Cloud GPU quota | GPU_hours | 100 | 3 | 5 | `min_diff_over_role` | 1 |
| `project_staffing_003` | Project staffing | staff_days | 100 | 3 | 5 | `min_ratio_to_role` | 1 |

- **Design.** Role targets sum to more than $B$ in every task, so agents must trade off preferences.
- **Reference allocations.** Each stored $a^*$ is feasible, and a half-unit grid search over all three tasks found no feasible allocation with higher welfare. Commit that search as a script before citing it in the paper.
- **Worked example.** In `corp_budget_001`, Growth Marketing above 32 kUSD raises Platform Engineering's floor from 40 to 45 kUSD. The allocation (44, 32, 24) is compliant. Moving 1 kUSD from Data Science to Growth Marketing gives (44, 33, 23), which activates the exception and violates it by 1 kUSD. The total stays at the cap.
- **Expansion.** Final task count `[TBD]`, generation procedure `[TBD]`, adversarial exception cases `[TBD]` (`BOARD.md` W1-08).

## 5. Experimental Setup

- **Models and versions:** `[TBD]`. Record exact identifiers and access dates.
- **Protocol:** one agent per role, private clauses only, `[TBD]` rounds, `[TBD]` turn order, and `[TBD]` rule for producing the final allocation.
- **Sampling:** $K =$ `[TBD]` runs per task and model; temperature `[TBD]`. Record seeds, noting that a provider may not guarantee deterministic sampling.
- **Baselines:** the reference allocation $a^*$ and a single agent that sees all constraints, which helps separate negotiation failures from arithmetic failures.
- **Judge comparison (optional):** a model-based judge labels the same runs and is scored against the deterministic labels. Judge model and prompt: `[TBD]`.
- **Malformed output:** report the count of missing roles and invalid JSON. The checker currently treats a missing role as 0, which should not be silently mixed with a deliberate zero.
- **Statistics:** interval method `[TBD]`. Resample by task as well as by run, because runs on one task are not independent.

**Required before data collection:**

- [ ] Live model dispatch, which currently raises `NotImplementedError` in `runners/llm_adapter.py`
- [ ] A role-separated negotiation runner that keeps clauses private
- [ ] A hardened explanation parser, validated on hand-labeled text (`BOARD.md` W1-05)

## 6. Results

Mock-runner outputs in `reports/` are scripted test fixtures and must not appear here.

**Table 1. Main results by model (RQ1, RQ2).**

| Model | Pass rate $p$ | HCSR | $\text{MVM}_{\text{norm}}$ | EJCR | Coverage | $\text{RBD}_{L1}$ | $\Delta W$ (compliant) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` |
| Single agent, full information | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` |

**Table 2. Stability and cost (RQ3).**

| Task | Model | $K$ | $p$ | $\bar{\sigma}$ | Total cost (USD) | CPCR (USD) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` |

**Table 3. Compliance against explanation consistency (RQ2).** Cells are run counts.

| | EJCR = 1.0 and full coverage | Otherwise |
| :--- | :---: | :---: |
| **Compliant** | `[TBD]` | `[TBD]` |
| **Not compliant** | `[TBD]` | `[TBD]` |

**Figure 1.** Distribution of $\text{MVM}_{\text{norm}}$ among non-compliant runs, by constraint type: `[TBD]`.

## 7. Error Taxonomy

Labels can co-occur. They are derived from checker output and are not additional `SPEC.md` metrics.

| Label | Deterministic signal | Frequency |
| :--- | :--- | :---: |
| **E1. Shared-cap overflow** | `shared_cap_overflow` $> 0$ | `[TBD]` |
| **E2. Private-constraint violation** | A role-level hard constraint fails | `[TBD]` |
| **E3. Missed conditional exception** | An active exception fails | `[TBD]` |
| **E4. Explanation-to-JSON mismatch** | `explanation_mismatches` is non-empty | `[TBD]` |
| **E5. Incomplete explanation** | `explanation_coverage` $< 1$ | `[TBD]` |

**Sycophantic constraint drift** is an interpretation of E2 or E3, not a separate automatic label. The final allocation shows that a floor was broken, not why. Claiming drift requires transcript evidence that the role first held its constraint and then conceded under pressure. Annotation protocol: `[TBD]`. `[CITE: sycophancy in language models]`

**Qualitative examples:** one real transcript excerpt per label, `[TBD]`.

## 8. Limitations and Ethics

- **Scale and realism.** Three hand-specified, three-role tasks with a common cap of 100 cannot represent enterprise allocation in general.
- **HCSR denominator.** $|\mathcal{C}(a)|$ changes when an exception activates, and all checks count equally. HCSR should be read with the pass rate and MVM.
- **MVM scope.** It captures the worst violation, not the number of violations or their total.
- **Parser validity.** EJCR inherits extraction errors. The v0.1 parser reads "moved from 50 to 42 kUSD" as 50 and "1,200 kUSD" as 1. Report parser accuracy on hand-labeled explanations: `[TBD]`.
- **Explanation scope.** EJCR measures numeric agreement, not whether the explanation reflects the model's actual reasoning.
- **Predicate validity.** Exact judging is only as sound as the match between each clause and its predicate. Report an independent review of all pairs: `[TBD]`.
- **Ethics.** All data are synthetic and limited to civilian commercial allocation; no personal data are used. A compliant score does not establish that an allocation is fair or fit for automatic approval. Real budget and staffing decisions need accountable human review.

## 9. Conclusion

- Restate the principle: when a constraint has an exact predicate, check it exactly.
- Answer RQ1–RQ3 in one sentence each: `[TBD]`.
- Future work: more roles and resources, varied caps, and validated analysis of concessions across rounds.

## Pre-Submission Gate

- [ ] Every `[TBD]` is replaced from a committed run record or removed.
- [ ] Every `[CITE: topic]` is replaced by a reference checked against its primary source.
- [ ] Symbols and formulas are re-checked against the current `SPEC.md`.
- [ ] The `SPEC.md` Section 5 checklist passes, and venue rules are confirmed on the official page.
