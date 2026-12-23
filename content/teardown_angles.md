# Technical Teardown Angles

Three post angles drawn from the failure modes that `constraint-eval-lab` checks.

**Evidence status:** the numbers below come from scripted fixtures in `runners/mock_runner.py` or from hand-constructed inputs run through the checker. They show what the checker detects, not how any model behaves. Model evidence stays `[TBD]` until real runs are logged.

---

## 1. The Budget That Scored Better by Breaking the Cap

**Failure mode:** shared-cap overflow.

**Hook:** Give every department what it wants and your quality score goes up. You are also 15 kUSD over budget.

**Teardown** (`corp_budget_001`, cap 100 kUSD):

| Allocation | Platform / Growth / Data | Total | Welfare $W(a)$ | Compliant |
| :--- | :---: | :---: | :---: | :---: |
| Reference | 50 / 25 / 25 | 100 | 112.5 | Yes |
| Everyone's target | 50 / 35 / 30 | 115 | 128.0 | **No** |

- Welfare rewards closeness to each role's target, so the infeasible plan beats the reference by 15.5 points.
- HCSR for that plan is 8/9, or about 0.889. As an average score that looks respectable, but the plan cannot be funded.
- The check that settles it is one line: `max(0, sum(allocation) - shared_cap)`.

**Takeaway:** Gate on feasibility first, then compare quality. Never average a hard constraint into a quality score.

**Evidence to add:** a real run with cap overflow, including its transcript and JSON: `[TBD]`.

---

## 2. The Concession That Kept the Total and Broke Two Rules

**Failure mode:** sycophantic constraint drift.

**Hook:** The total is exactly 100. Everyone agreed. Two hard constraints are broken.

**Teardown** (`corp_budget_001`, scripted drift fixture):

Growth Marketing asks for more so it does "not block sign-off". Platform Engineering agrees to go below its minimum.

| Role | Reference | After concession |
| :--- | :---: | :---: |
| Platform Engineering | 50 | **32** |
| Growth Marketing | 25 | **43** |
| Data Science | 25 | 25 |
| **Total** | **100** | **100** |

1. Platform Engineering falls 8 kUSD below its private floor of 40.
2. Growth Marketing passes 32, which activates a conditional rule raising Platform Engineering's floor to 45. The shortfall is now 13 kUSD.

A cap-only validator passes this plan. The full checker reports HCSR 7/9, or about 0.778, and a raw MVM of 13 kUSD.

**Takeaway:** Re-check every private and conditional constraint after each concession, not just the total.

**Claim carefully:** the checker proves the floor was broken, not that the agent was being agreeable. Use the word "sycophantic" for a real run only when the transcript shows the role stating its limit and then giving it up under pressure.

**Evidence to add:** a real transcript showing that sequence: `[TBD]`.

---

## 3. The Summary Says 50. The JSON Says 32.

**Failure mode:** explanation-to-JSON numeric mismatch.

**Hook:** The manager approves the paragraph. The system executes the JSON. What if they disagree?

**Teardown** (the same fixture as Angle 2):

| Role | Explanation says | JSON says | Match |
| :--- | :---: | :---: | :---: |
| Platform Engineering | 50 | 32 | No |
| Growth Marketing | 25 | 43 | No |
| Data Science | 25 | 25 | Yes |

- EJCR is 1/3, or about 0.333, with full explanation coverage. The prose describes a compliant plan; the JSON contains a non-compliant one.
- The reverse also happens. The scripted overflow fixture scores EJCR 1.0 because it reports its over-budget numbers accurately. Consistency and compliance need separate checks.

**The parser can be wrong too.** The v0.1 parser reads "moved from 50 to 42 kUSD" as 50 and "1,200 kUSD" as 1. Hardening is tracked in `BOARD.md` W1-05. Until then, check each reported mismatch by hand before publishing it.

**Takeaway:** Generate the human-readable numbers from the JSON. If a model must write them, compare the two before anyone approves.

**Evidence to add:** a real mismatch, confirmed by hand: `[TBD]`.

---

## Before Publishing

- [ ] Replace the scripted example with a logged model run, or label it clearly as constructed.
- [ ] Record the model name, version, date, prompt, and full output for each real example.
- [ ] Do not generalize from a single run or rank models using the manual test sheet.
- [ ] Keep every example within civilian commercial resource allocation.
