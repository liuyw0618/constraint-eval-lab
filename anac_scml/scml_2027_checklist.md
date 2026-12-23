# ANAC / SCML 2027 Lightweight Participation Checklist

This note is a working checklist for a possible SCML entry under ANAC 2027. It is not a substitute for the official pages. Competition dates, tracks, eligibility, scoring, and submission rules change. Every dated or rule-bearing item below is tagged `[VERIFY_OFFICIAL_PAGE]`.

Primary pages to re-check immediately before any registration or upload:

- ANAC hub: https://anac.cs.brown.edu/ `[VERIFY_OFFICIAL_PAGE]`
- SCML 2027 live page: https://anac.cs.brown.edu/scml `[VERIFY_OFFICIAL_PAGE]`
- Registration: https://anac.cs.brown.edu/register `[VERIFY_OFFICIAL_PAGE]`
- Archived SCML 2026 page (historical only): https://anac.cs.brown.edu/scml2026 `[VERIFY_OFFICIAL_PAGE]`

Snapshot used while drafting this note: 2026-12-23. Re-read the live pages; do not treat this file as frozen rules.

---

## 1. What SCML is

- SCML asks teams to build an autonomous factory-manager agent that buys inputs and sells outputs by bilateral negotiation. `[VERIFY_OFFICIAL_PAGE]`
- Negotiations are private to the parties involved, can run concurrently, and use interdependent utilities. `[VERIFY_OFFICIAL_PAGE]`
- The usual research platform named on the SCML pages is NegMAS, with SCML as the supply-chain simulation on top of it. `[VERIFY_OFFICIAL_PAGE]`
- This lab's civilian budget/quota harness is **not** an SCML agent. Any competition entry would be a separate NegMAS/SCML codebase that still has to obey the official protocol. `[VERIFY_OFFICIAL_PAGE]`

---

## 2. ANAC 2027 venue and leagues

- ANAC 2027 is described as the 18th edition, planned with IJCAI 2027 in Kyoto, Japan, 7-13 August 2027. `[VERIFY_OFFICIAL_PAGE]`
- The ANAC hub currently says the 2027 call for participation and submission deadlines will be published when confirmed. `[VERIFY_OFFICIAL_PAGE]`
- Leagues named on the ANAC 2027 hub at draft time: Automated Negotiation League (ANL), Supply Chain Management League (SCML), Human-Agent Negotiation (HAN), and the new Hybrid Intelligence (HI) league. `[VERIFY_OFFICIAL_PAGE]`
- The hub also says ANAC 2027 is expected to keep the 2026 leagues and add HI, with rules, tracks, and prizes confirmed in the CFP. Treat "expected" as unconfirmed. `[VERIFY_OFFICIAL_PAGE]`

---

## 3. SCML 2027 status observed on 2026-12-23

- The SCML live page title referred to ANAC 2027 / IJCAI 2027 and showed "Submission open". `[VERIFY_OFFICIAL_PAGE]`
- An October 2026 news item said SCML 2027 was in preparation and that rules, including which tracks run, plus all deadlines, were still to be announced. `[VERIFY_OFFICIAL_PAGE]`
- The same page still described OneShot and Standard tracks and Classic / RL skeletons. Confirm whether those tracks actually run in 2027. `[VERIFY_OFFICIAL_PAGE]`
- Important Dates table on the SCML page at draft time:

| Item | Value shown on the live page | Check |
| :--- | :--- | :--- |
| Submissions open | December 10th, 2026 (AoE) | `[VERIFY_OFFICIAL_PAGE]` |
| Preliminary Submission | TBA | `[VERIFY_OFFICIAL_PAGE]` |
| Final Submission | TBA | `[VERIFY_OFFICIAL_PAGE]` |
| Report Submission | TBA | `[VERIFY_OFFICIAL_PAGE]` |
| Finalist Announcement | TBA | `[VERIFY_OFFICIAL_PAGE]` |
| Winner Announcement | TBA | `[VERIFY_OFFICIAL_PAGE]` |

- Do **not** reuse SCML 2026 dates (preliminary / final / report deadlines from the archived 2026 season) as 2027 deadlines. `[VERIFY_OFFICIAL_PAGE]`

---

## 4. Participation protocol checklist

Work through these in order. Re-verify each rule on the official page before acting.

1. **Register an account and a team.** The SCML page says one team per submission. `[VERIFY_OFFICIAL_PAGE]`
2. **Read the 2027 call for participation** once it is posted, then the track overview and tutorial. Do not implement against 2026 CFP text unless the 2027 CFP says those rules still apply. `[VERIFY_OFFICIAL_PAGE]`
3. **Choose track(s)** only after 2027 tracks are confirmed. If OneShot and Standard both run, they are separate submissions with different game dynamics. `[VERIFY_OFFICIAL_PAGE]`
4. **Start from the official skeleton** for the chosen track (Classic or RL, if those templates remain). `[VERIFY_OFFICIAL_PAGE]`
5. **Name the agent class uniquely in PascalCase.** The live page says placeholder names such as `MyAgent` are rejected. Confirm the 2027 naming rule. `[VERIFY_OFFICIAL_PAGE]`
6. **Upload early.** The page says every upload is test-run automatically. Use those failures; do not wait for the final deadline. `[VERIFY_OFFICIAL_PAGE]`
7. **Watch live tournaments and standings** during the season, and re-upload until the official deadline. `[VERIFY_OFFICIAL_PAGE]`
8. **Submit the short academic report** (or written description) required to qualify for the finals, before the report deadline. `[VERIFY_OFFICIAL_PAGE]`
9. **Check finals logistics** (in-person vs remote, presentation, travel support) only after finalists are announced. `[VERIFY_OFFICIAL_PAGE]`

---

## 5. Engineering notes before writing an agent

- Confirm the required Python / NegMAS / SCML versions for 2027. `[VERIFY_OFFICIAL_PAGE]`
- Confirm whether MARL / Gymnasium support from the 2026 season is still offered. `[VERIFY_OFFICIAL_PAGE]`
- Confirm the negotiation protocol (historically alternating offers: accept, counter, or walk away) and per-negotiation time limits. `[VERIFY_OFFICIAL_PAGE]`
- Confirm simulation length, wall-clock limits, and whether agents are reset between simulations. `[VERIFY_OFFICIAL_PAGE]`
- Confirm whether learning across simulations is forbidden and whether within-simulation opponent names may be remembered. `[VERIFY_OFFICIAL_PAGE]`
- Confirm upload packaging, allowed dependencies, and any ban on placeholder module paths. `[VERIFY_OFFICIAL_PAGE]`
- Confirm fairness limits such as agents-per-team or agents-per-participant; 2026 introduced such limits mid-season. `[VERIFY_OFFICIAL_PAGE]`
- Keep secrets, tokens, and personal credentials out of the uploaded agent. `[VERIFY_OFFICIAL_PAGE]`

---

## 6. Report and qualification

- Qualification for finals has historically depended on both a working agent and a submitted report. Confirm the 2027 rule. `[VERIFY_OFFICIAL_PAGE]`
- SCML 2026 publicly disqualified at least one agent for a missing report and description. Do not assume a high leaderboard score is enough. `[VERIFY_OFFICIAL_PAGE]`
- Optional slides, posters, or videos, if offered, may have no effect on scoring. Confirm before spending time on them. `[VERIFY_OFFICIAL_PAGE]`

---

## 7. Mapping back to this lab (optional, not a competition requirement)

If the team later studies negotiation traces from a civilian SCML-style setting, keep evaluation deterministic: contract quantities, prices, and inventory bounds should be checked by code. Do not use an LLM judge for hard protocol or inventory violations.

Do not paste SCML agent code, private tournament logs, or non-English notes into this repository unless they are English, licensed for reuse, and still civilian in presentation.

---

## 8. Pre-submission gate

- [ ] Re-opened https://anac.cs.brown.edu/ and https://anac.cs.brown.edu/scml on the submission day. `[VERIFY_OFFICIAL_PAGE]`
- [ ] 2027 CFP downloaded or bookmarked; 2026 CFP not used as the authority. `[VERIFY_OFFICIAL_PAGE]`
- [ ] Track, skeleton, naming rule, and deadlines copied from the live 2027 page, not from this checklist. `[VERIFY_OFFICIAL_PAGE]`
- [ ] Agent uploaded and automatic test-run passed. `[VERIFY_OFFICIAL_PAGE]`
- [ ] Report submitted before the official report deadline. `[VERIFY_OFFICIAL_PAGE]`
- [ ] Time zone confirmed (the SCML 2027 dates table used AoE at draft time). `[VERIFY_OFFICIAL_PAGE]`

Official pages win over this file whenever they disagree.
