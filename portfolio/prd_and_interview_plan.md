# PRD and Discovery Plan: `constraint-eval-lab`

**Product:** an open-source command-line tool that checks whether AI agents dividing a shared budget, quota, or headcount produced a result that is feasible and accurately described.
**Stage:** working prototype. No user interviews have been completed.
**Owner:** `[TBD: name, personal contribution, and use of AI coding tools]`

## 1. Summary

An agent can return valid JSON, a confident summary, and a budget split that breaks a department's minimum. Teams that check only the format or the total would miss it.

**The bet:** some teams need an exact, repeatable check for this, and would run it themselves. The prototype is enough to test that bet. Everything beyond it waits for evidence from 10–15 interviews.

**What is known and what is not:**

| Claim | Evidence | Confidence |
| :--- | :--- | :--- |
| These failures can be detected exactly | Automated tests on constructed cases | High |
| Final answers can hide problems that occurred along the way | One manual pilot: 4 assistants, one run each. All final answers passed; two runs had events worth reviewing | Low |
| Current models fail often enough to matter | None: `[TBD]` | Unknown |
| Teams feel this problem in production | None: `[TBD]` | Unknown |

The pilot weakens the case as much as it supports it: every final answer was feasible.

## 2. Problem Hypothesis

> When an agent allocates a limited resource under rules held by different parties, teams lack a cheap, trustworthy way to know that the result obeys every rule and that the written explanation matches what will be executed.

This breaks into three parts, each of which could be false:

1. **It happens.** Teams already let agents propose or make such allocations.
2. **It hurts.** Errors reach a person or system that acts on them, with a real cost.
3. **It is unsolved.** Existing checks, scripts, or human review are not good enough.

## 3. Target Users

| | AI evaluation teams | Enterprise agent builders |
| :--- | :--- | :--- |
| **Job** | Decide whether a model or prompt is good enough to ship | Ship an agent that proposes budgets, quotas, or staffing |
| **Likely current approach** (to verify) | Custom scripts, model-based judges, manual review | Schema validation, business rules, human approval |
| **Possible value** | Reproducible failures with an exact cause | A regression check before release |
| **Reason to reject us** | Our tasks do not resemble theirs | Rules already live in their own systems |

**Interview first:** enterprise agent builders. They own the consequences, so they can show whether the problem exists at all. Evaluation teams may like the method without having the problem.

**Not targeted:** finance staff who approve budgets, and consumers. Both would need a finished application, not a test tool.

## 4. Product Scope

**User story:** as an agent builder, I run one command against my model with my own API key and get a report showing which runs broke which rule, by how much, and whether the explanation matched.

| Must have | Status |
| :--- | :--- |
| Offline demo without an API key | Working |
| Exact checks with the failed rule and size of violation | Working |
| Single-file HTML report that opens offline | Working |
| Multi-agent negotiation with private rules and sealed votes | Working offline; not yet run with a live model |
| Dry run by default, with a call limit | Working |
| Saved transcripts for every run | **Missing.** Required before paid runs |
| Import of a user's own logged decisions | Not built. Candidate next step if interviews support it |

**Acceptance criteria for the prototype:**

- A new user gets a report from the offline demo within 10 minutes of cloning. `[TBD: test with 3 people]`
- The same input always gives the same verdict.
- Every failed run names at least one cause: a broken rule or an unreadable final answer.
- No API call is made unless the user passes `--live`.

## 5. Scope Cuts and Non-Goals

Each cut has a reason and a condition for revisiting it. A single enthusiastic interview does not meet any condition.

| Cut | Why | Revisit only if |
| :--- | :--- | :--- |
| **SaaS hosting** | Adds security, uptime, and data-handling duties before demand is known. Budget data is also sensitive | At least 5 of 10–15 interviewees describe a recent, costly failure **and** at least 3 cannot run a local tool |
| **User accounts** | A local tool has nothing to log in to | Hosting is justified |
| **Billing** | Charging needs proven value; a payment page does not test it | At least 2 teams commit to a paid pilot |
| **LLM-as-a-Judge for verdicts** | "Is the total at most 100?" has an exact answer. A model adds cost and variation | Never for hard rules. Possible for subjective qualities, if validated against people |
| **Web dashboard** | The static report already answers "what failed?" | Users repeatedly build their own comparison across reports |
| **Automatic rule extraction from text** | A wrongly extracted rule gives a confidently wrong verdict | Writing rules by hand proves to be the main barrier to use |

**Not a contradiction:** the research paper compares the checker with a model-based judge. There the judge is the subject of the study. It never decides a verdict in the product.

**Default outcome:** stop at the open-source tool and static report. That is a complete result, not a failed startup.

## 6. Why These Metrics

Each metric must change a decision. If two always led to the same action, one would be cut.

**Five core metric groups**

| Metric | Question it answers | Decision it informs |
| :--- | :--- | :--- |
| **HCSR**, with full compliance as the gate | Were all hard rules met? | Block or allow the result |
| **MVM**, worst violation | How bad was the miss? | Which failure to fix first |
| **EJCR**, explanation match | Does the summary match the data? | Whether approvers can rely on the text |
| **RBD**, distance from a reference | Is a feasible result also a good one? | Choosing between compliant models |
| **RRS / CPCR**, stability and cost | Is it repeatable, and what does success cost? | Model choice and budget |

**Three trajectory metrics**

| Metric | Question it answers | Decision it informs |
| :--- | :--- | :--- |
| `first_violation_turn` | When did it first go wrong? | Where to add a check |
| `intermediate_violation_count` | How often was a bad plan on the table? | Whether checking only the final answer is safe |
| `recovered_by_final` | Did it fix itself? | Whether to interrupt a run or let it finish |

**Three judgment calls:**

- **Averages do not decide.** A plan can pass 8 of 9 checks and still be impossible to fund. Full compliance is the gate; averages only help diagnosis.
- **Agreement is not correctness.** Agents can all accept an infeasible plan. The headline rate for negotiations therefore requires both agreement and compliance.
- **Report what the metric cannot show.** The checker proves that a rule was broken, not why. Calling it "sycophancy" needs evidence from the transcript.

## 7. Success Measures

**Learning goal:** decide within 10–15 interviews whether to continue, narrow, or stop.

| Measure | Target |
| :--- | :--- |
| Interviews completed with people who built or evaluated an agent in the last 6 months | 10–15 |
| Interviewees who show a real artifact, such as a log, script, or incident note | At least 5 |
| Assumptions in Section 9 marked supported or falsified | All six |
| Teams that run the tool on their own data without help | At least 3 |

Repository stars, compliments, and "I would use this" do not count as evidence.

## 8. Interview Guide

**Format:** 30 minutes, one interviewer, notes taken with permission. Aim for 8–10 agent builders and 4–5 evaluation leads, recruited from more than one company and network.

**Rules**

- Ask about specific past events, not opinions or predictions.
- Do not name the product, the failure types, or the metrics before the final question.
- Do not suggest answers. After a question, wait.
- If asked what you are building, say: "I'd like to hear about your work first. I'll explain at the end."
- Do not collect confidential figures, customer names, or personal data.

**Screening:** "What was the last AI agent you worked on, and what was your part in it?" Continue only if the person did hands-on work in the last six months.

**Questions**

| # | Question | What it tests |
| :---: | :--- | :--- |
| 1 | Walk me through the last agent you put in front of users or colleagues. What did it do? | Context |
| 2 | What decisions or outputs did it produce that someone acted on? | A1 |
| 3 | Tell me about the last time its output was wrong. What happened next? | A2 |
| 4 | How did you find out? | A3 |
| 5 | What did that cost, in time, money, or trust? | A2 |
| 6 | Before that release, how did you decide it was ready? | A3 |
| 7 | Could you show me, or describe step by step, the check you ran most recently? | A3 |
| 8 | Which parts of that process take the most time? When did you last do them? | A3 |
| 9 | What have you tried in order to improve it? What happened to those attempts? | A2, A4 |
| 10 | Where do the rules your agent must follow live today? Who changes them? | A5 |
| 11 | When the agent explains its output, who reads that, and what do they do with it? | A6 |
| 12 | What tools or services have you paid for or built in this area? How was that decided? | A4 |

**Follow-ups:** "Can you give me an example?" "What happened then?" "How often in the last three months?" "Why did you do it that way?"

**Closing**

- "What should I have asked that I didn't?"
- "Who else deals with this? Would you introduce me?"
- Only now, and only if the problem came up unprompted: offer to run the tool on a sanitized example. Whether they send one is stronger evidence than what they say.

**Questions to avoid**

| Leading | Why it fails | Ask instead |
| :--- | :--- | :--- |
| "Do your agents break budget limits?" | Supplies the problem | Question 3 |
| "Would you use a tool that checks this?" | Invites a polite yes | Question 9 |
| "How much would you pay?" | Asks for a guess | Question 12 |
| "Isn't it risky to use an LLM as a judge?" | Pushes our opinion | Question 6 |

**After each interview,** within one hour, record facts and quotes separately from interpretation, and note whether each problem was raised unprompted.

## 9. Assumption and Falsification Tracker

Thresholds are set before the first interview and should not be changed afterward. They are judgment calls for a small sample, not statistical tests. Review them after interviews 5, 10, and 15.

| ID | Assumption | Supported if | Falsified if | For / against / unclear | Status |
| :---: | :--- | :--- | :--- | :---: | :--- |
| **A1** | Teams use agents to divide limited resources under several parties' rules | At least 5 describe a current or recent case | 2 or fewer after 10 interviews | 0 / 0 / 0 | Untested |
| **A2** | Rule-breaking outputs cause costly problems | At least 5 describe a specific incident and its cost, unprompted | 2 or fewer after 10 interviews | 0 / 0 / 0 | Untested |
| **A3** | Current checks miss these errors or take too much effort | At least 5 describe a miss or repeated manual work | Most say existing rules or reviews handle it | 0 / 0 / 0 | Untested |
| **A4** | Teams already spend time or money on this | At least 4 have built or bought something | Nobody has tried to solve it | 0 / 0 / 0 | Untested |
| **A5** | Teams can state their rules precisely enough to check | At least 5 can point to written or coded rules | Most say the rules are informal or change per case | 0 / 0 / 0 | Untested |
| **A6** | A mismatch between explanation and data matters | At least 3 describe someone acting on the text | Nobody reads the explanation | 0 / 0 / 0 | Untested |

**Interview log**

| # | Date | Segment | Role (no names) | Most recent relevant event | Problem raised unprompted? | Artifact seen? | Assumptions affected |
| :---: | :--- | :--- | :--- | :--- | :---: | :---: | :--- |
| 1 | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` |
| 2 | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` |
| 3 | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` |

## 10. Decision Rules

| Result after 10–15 interviews | Action |
| :--- | :--- |
| A1 or A2 falsified | Stop product work. Keep the tool as a research and portfolio artifact |
| A1 and A2 supported, A3 falsified | Publish the method; do not build a product |
| A1–A3 supported, A5 falsified | Study how teams write rules before adding features |
| A1–A5 supported | Build one feature: importing a team's own logged decisions. Test it with 3 teams |
| A6 falsified | Drop explanation matching from the product; keep it in the research |
| Anything else | Continue to 15 interviews, then choose the smallest test that resolves the unclear assumption |

Hosting is considered only when its own condition in Section 5 is met.

## 11. Risks

| Risk | Response |
| :--- | :--- |
| Models improve until final answers rarely fail | Measure it. If so, focus on process failures and cost, or stop |
| Three-role synthetic tasks look unlike real work | Ask for sanitized examples and compare their structure |
| Interviewees are friendly contacts | Track the source of each interview; seek people outside the network |
| A rule is encoded wrongly | Have a second person review every rule and its predicate |
| Results are read as a model ranking | State the sample size, date, and settings with every result |

## 12. Next Steps

1. Save full transcripts, then run the small live pilot (`DISPATCH/inbox/w2_12_greenlight.md`).
2. Test the interview guide on two people and remove questions that produce opinions.
3. Complete five interviews, then review Section 9.
