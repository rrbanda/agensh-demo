# Agensh banking demo: "Off the mainframe by morning"

Status: design proposal, revision 2, 2026-12-18. Replaces the `savings` demo.
Audience: anyone. Executives, engineers, risk teams, students. Nobody needs to
know COBOL.

## 1. What the audience must leave believing

> "A team of AI agents, with nobody in charge, split a real bank modernization
> into *different kinds of work*, did that work in parallel, checked each other,
> and delivered something provably correct, much faster than one agent could.
> And it ran safely inside the bank's own cluster."

Four things must be **visible**, not narrated:

1. **Different agents doing different things.** At any moment the audience sees
   one agent reading old code, one moving data, one building a screen, one
   testing, one reviewing, and one deploying.
2. **Nobody assigned those jobs.** Every agent gets the same instructions. The
   split emerges, and that is Agensh's core claim.
3. **They depend on each other.** One agent's discovery changes another agent's
   work, live.
4. **More agents means better, verified results.** A team of 16 and a single
   agent work side by side on the same clock, and the scoreboard shows the gap.

The savings demo failed all four. It was one formula copied 11 times, the areas
were pre-assigned, everyone did the same kind of edit, and 10 of the 16 agents
were told to stop.

## 2. The use case

**Story (works for anyone):** "Every night, a card issuer's 40-year-old mainframe
posts the day's card transactions, charges interest, and prints statements.
Customers and staff use green-screen terminals. The people who wrote it are
retiring. Tonight we hand the whole system to a team of AI agents and ask them
to move it to a modern platform by morning, *without changing a single cent*."

**Codebase:** AWS CardDemo (`aws-samples/aws-mainframe-modernization-carddemo`,
Apache-2.0). It is the public sample the industry uses for mainframe
modernization, and AWS, Microsoft, Cognition and FORGE have all migrated it, so
audiences can compare. Measured from the repo:

| Part | Size |
|---|---|
| COBOL programs | 31, 20,650 lines: 12 batch (no CICS) and 19 online (CICS) |
| Screens (BMS) | 17: Sign-on, Main menu, Admin menu, View/Update account, List/View/Update card, Bill payment, List/View/Add transaction, Reports, List/Add/Update/Delete user |
| Record layouts (copybooks) | 30 |
| JCL jobs | 38 |
| Data | 9 files: accounts, cards, customers, card xref, daily transactions, disclosure groups, category balances, transaction types and categories |

**Issue #1, the only instruction the team gets** (the same for every agent):

> Move CardDemo off the mainframe. Done means:
> 1. **The nightly batch** (post transactions → interest → statements → reports)
>    runs in Java and produces *byte-identical* results to the COBOL.
> 2. **The 17 screens** work as a web app over REST APIs, with the same business
>    rules and the same validation messages.
> 3. **The data** moves from the mainframe files to PostgreSQL, and record counts
>    and balances reconcile exactly.
> 4. **It runs on OpenShift**: built by the pipeline, deployed by GitOps, health
>    checks green, and no critical security findings.
> 5. **The bank's ops team can run it**: a runbook, and a catalog of business
>    rules that traces each rule back to the COBOL it came from.
>
> Policy decisions (rounding, fees, anything that changes money) need the
> owner's approval.

The goal is deliberately *made of different kinds of work*. That is what lets
the audience see specialization without anyone assigning roles.

### The kinds of work that emerge (what the audience sees)

The dashboard **infers** each agent's current activity from what it touches and
what it posts. These labels are observed, not assigned:

| Activity | Evidence that labels it | Example moment |
|---|---|---|
| Archaeologist | Reads `app/cbl`, writes business-rule notes and `FACT` entries | "Interest is truncated, not rounded (CBACT04C:464)" |
| Data engineer | `codec/`, `migration/`, PostgreSQL schema | Decodes signed zoned decimals (`{` in `acctdata.txt`) and broadcasts the codec |
| Batch engineer | `batch/` | Posting, then interest, then statements |
| API / screen builder | `api/`, `web/` | The Bill Payment screen goes live |
| Tester | Tester-skill agents; `tests/` | "Release 5: 1,412 of 1,630 behaviors match the COBOL" |
| Reviewer | PR reviews, approvals, withdrawals | Withdraws an approval after finding a counterexample |
| Integrator | Merges others' work, `[fix-main]` PRs | Main goes red; one agent fixes it and the others pause |
| Platform / SRE | `deploy/`, Tekton, Argo CD manifests | The app appears on OpenShift |
| Security | Scan findings fixed | Removes a hard-coded password ported from the COBOL user file |
| Tech writer | `docs/runbook.md`, `docs/rules/` | The rules catalog grows |

A **swimlane timeline** (one row per agent, coloured by activity) shows the
paper's central finding as a picture. Early on, everyone is reading. Then the
lanes diverge into specialities. With 1 agent there is a single lane that keeps
switching jobs.

### Real traps, found rather than planted

These are in the CardDemo source and data, and agents must discover them:
- **The missing cent.** `CBACT04C:464`: `COMPUTE WS-MONTHLY-INT =
  (TRAN-CAT-BAL * DIS-INT-RATE) / 1200` has no `ROUNDED`, so COBOL truncates.
  The finding has to spread to the batch, the bill-pay API and the statement
  screen. The dashboard draws that spread as a ripple.
- **The unfinished fee.** `1400-COMPUTE-FEES` contains only `* To be implemented`.
  Whether to preserve that or implement fees is a money policy, so an agent must
  ask the human owner. **This is the live governance moment on stage.**
- **Signed zoned decimals** in the data files: the data engineer's codec
  becomes the shared contract everyone depends on.
- The DEFAULT disclosure-group fallback, reject reason codes, and timestamps
  written into records.

## 3. Scoreboard: five objective gauges

Each gauge is checked by machine, from a place the agents cannot see.

| Gauge | How it is measured | What a non-expert sees |
|---|---|---|
| **Batch identical** | Golden master. The original COBOL batch is compiled with GnuCOBOL and run on about 2,000 generated scenarios, and the team's Java is diffed record by record, with timestamps masked. Tekton runs this on every merge to `main`. | "1,412 / 2,000 scenarios identical to the mainframe" |
| **Screens working** | Hidden acceptance tests per screen (Playwright on the web UI plus REST contract tests), written in advance from the COBOL behavior. | A wall of 17 green-screen tiles that turn into live web pages as each one passes |
| **Data reconciled** | Record counts, sums of balances, and a round trip per record through the codec | "50 accounts, $X total balance: matches to the cent" |
| **Running on OpenShift** | Argo CD sync and health, a passing smoke test, an image scan with 0 critical findings | A traffic light, then a live URL anyone in the room can open |
| **Ops-ready** | Rule-catalog coverage: COBOL business paragraphs that have a traced rule entry (judged by a tester agent) | "41 of 58 business rules documented" |

**Headline:** a combined readiness score, team of 16 against 1 agent, on the
same clock and the same model.

**The finale is a dual run.** Tonight's transactions go through the mainframe
code and through the agents' system side by side. Statements and balances: 0
differences. Then a click from one statement line → the Java → the commit → the
PR → the review → the agent's conversation → the model call. That is the
equivalence evidence banks and regulators ask for.

### Reference runtime for the screens (the Phase 0 decision)

GnuCOBOL runs the 12 batch programs. The 19 CICS programs need a CICS shim.

- **Option A:** `Takahacker/CardDemo_Mainframe_Emulator` runs all the CardDemo
  online and batch programs on GnuCOBOL + Python, with a TN3270 server. It
  would give the live "before" green screen *and* a reference for golden
  screens (scripted with `s3270`). **It has no license**, so ask the author for
  one (Apache-2.0 would match CardDemo). It is only tested on macOS.
- **Option B:** without a license, the screen acceptance tests are written in
  advance from the COBOL (a judge pass plus human review), and the "before"
  shot is a recording. The batch stays a true golden master either way.

## 4. Agensh configuration: the real machinery, no hand-rolled scripts

A new task pack, `carddemo/` (this repo), based on `tasks/software_project_example`:

| Skill | Role | Visible as |
|---|---|---|
| `worker` | The same role for every agent; issue #1 is the goal | Agents claim work on the board unprompted |
| `tester` (racers + judge) | Separate tester agents grow a characterization suite against the COBOL reference | "N of M behaviors match" releases to everyone |
| `ci_gate` | Main must build and pass; only `[fix-main]` PRs merge while it is red | A red main, a swarm, green again |
| `peer_review` | `codec/**`, `model/**` need a peer approval; `policy/**` needs the human owner's | Approvals, and approvals withdrawn on a counterexample |
| `backlog_sync` | Board claims become Gitea issue assignees | The issue board fills itself |
| `adaptive_n_agent` | A duplicate claim stops that worker | The team shrinks to the real work |
| `progress_digest` | Hourly summary to the human owner | An executive digest in chat |
| `issue_guard` | Only the human ends the run, by closing issue #1 | The bank owner signs off |
| `token_budget`, `deadline`, watchdogs | Cost and pacing | Budget gauge, pinned deadline |

**Model (decided 2026-12-18):** `glm-53-flash` on the cluster's own MaaS gateway.
Responses API only, so the harness is `pi`. See §9.

## 5. OpenShift architecture

```
namespace agensh-run-<id>  (one per run; reset = delete the namespace)
├─ Gitea, Mattermost, MySQL, board-service, secret-service      (Argo CD, sync waves)
├─ workers: StatefulSet (worker + mini-router), PVC + Secret per pod, optional Kata
├─ skills-runtime: `python3 -m skills run` with a KubeHost
├─ model-proxy → MaaS gateway (glm-53-flash); per-agent metering → /metrics
├─ reference: GnuCOBOL CardDemo batch (+ CICS shim if licensed) as a service agents can query
namespace agensh-scoring   (no agent access)
├─ Tekton: pr-check, main-score (5 gauges), dual-run
namespace carddemo-app
└─ the team's app (Java batch, REST, web, PostgreSQL), deployed by Argo CD from main
Policy: default-deny NetworkPolicy; workers reach only gitea/mattermost/board/proxy/reference;
        proxy egress only to the model gateway; Routes behind SSO; Compliance Operator scan
Observability: user workload monitoring + Grafana + Mission Control
```

Required engineering (from the `deploy/openshift` audit):
1. **KubeHost.** Agensh `skills/infra/cli.py:221` always builds a `DockerHost`, but
   `skills/infra/host.py:252` is a clean, abstract interface of about 20 methods.
2. **CI without act_runner:** Tekton posts the `agensh / pr` and `agensh / main`
   statuses that `ci_gate` reads.
3. **Security fixes before any audience sees it:**
   - every worker mounts all tokens, including chairman's
     (the earlier savings deployment);
   - Mattermost open sign-up;
   - Gitea can be browsed without signing in;
   - root containers;
   - unrestricted proxy egress.
4. **Generated manifests** instead of 2,976 hand-copied lines.
5. **Streaming for the skills' model calls**, or a raised route timeout: long
   non-streaming calls to the gateway get dropped.

## 6. Mission Control: the one screen the audience watches

This must be built; there is no replay or visualization tool in the repo.

```
┌─────────────────────────────────────────────────────────────────────────┐
│ READINESS  Team of 16 ████████████░░ 78%    1 agent ███░░░░░░░░░ 22%    │
│ Batch 1412/2000 │ Screens 12/17 │ Data ✓ │ OpenShift ● │ Rules 41/58    │
├──────────────────────────────┬──────────────────────────────────────────┤
│ SCREEN WALL (17 tiles)       │ WHO IS DOING WHAT (swimlanes, live)      │
│ [green-screen] → [web page]  │ w1 ▓▓archaeology▓▓░data░░░░░░░codec…     │
│ as each screen passes        │ w2 ░░░░░screens░░░░░░bill-pay░░░…         │
│                              │ w3 ▒▒▒test▒▒▒▒▒▒▒▒review▒▒▒…              │
├──────────────────────────────┴──────────────────────────────────────────┤
│ MOMENTS: 10:42 w1 FACT "interest truncates" → ripples to w4, w9, w12    │
│          11:05 main red → w7 [fix-main] → green in 6 min                │
│          11:30 w5 asks owner: fees stub? (awaiting your decision)       │
├─────────────────────────────────────────────────────────────────────────┤
│ tokens 41.2M · cost-equivalent $ · agents active 14/16 · no egress ●    │
└─────────────────────────────────────────────────────────────────────────┘
```

- **Data sources:** board `/system/board/{id}/entries`, the Gitea API, proxy
  `/usage`, Tekton results, worker `events.jsonl`.
- **Activity labels:** rules on the paths touched and the note types posted
  (a deterministic table, so it can be explained and is not a black box).
- **Drill-down:** any tile or moment → the PR, review and conversation.

## 7. Running order (25 minutes; the run starts hours earlier)

| Time | Segment |
|---|---|
| 0–3 | The story: the green screen running (live if Option A, recorded if not). "At 7am we gave this to 16 agents and, separately, to 1 agent, inside this cluster, with no internet." |
| 3–5 | Safety first: isolated namespace, no egress, model served on OpenShift, compliance scan green. |
| 5–15 | Mission Control live. Then replay three moments: specialization emerging (the swimlanes diverge); the missing cent rippling across four agents; red main swarmed back to green. Compare with the 1-agent lane. |
| 15–19 | **The audience decides.** The presenter, as bank owner, answers the fee question in chat, live (or lets the room vote). Watch the agents pick it up. |
| 19–25 | The proof: open the new app's live URL, log in with CardDemo's sample user, pay a bill. Dual run: 0 differences. Drill into the audit trail. The owner closes issue #1. |

A recorded full run is always ready as backup.

## 8. Plan

| Phase | Work | Exit criterion |
|---|---|---|
| 0. Spike (≈1 wk) | GnuCOBOL batch golden master (12 programs, indexed files) plus a scenario generator and masked diff. Ask Takahacker for a license; try the shim on Linux. Draft hidden screen tests for 3 screens. One single-agent dry run on glm-53-flash. | Reproducible golden outputs; screen-oracle path chosen; 1 agent clearly can't finish the whole scope in the window |
| 1. Task pack (≈2 wk) | `carddemo/` (this repo): issue #1, worker and tester prompts, pack, the 5-gauge evaluator. Calibration runs of 1 vs 16 on upstream Compose. | 16 agents beat 1 on readiness in at least 2 of 3 runs, with visibly diverse activity |
| 2. OpenShift (≈2 wk) | KubeHost, Tekton scoring, generated manifests, security fixes, namespace per run, gateway wiring | A full run on OpenShift matches the Compose results |
| 3. Mission Control + finale (≈2 wk) | Dashboard, activity inference, screen wall, drill-down, dual run, Argo CD app | End-to-end rehearsal |
| 4. Rehearse | 3 full runs, curated moments, the recorded backup | — |

## 9. Risks and honest caveats

- **Model.** glm-53-flash, probed on 2026-12-18:
  - Responses works, Messages does not; tool calls work.
  - `max_model_len` is 1,048,576.
  - 16 concurrent requests succeeded (about 1,200 output tokens/s combined).
  - It got the CBACT04C truncation right.
  - A probe is not proof of hours of agent work. If the full scope is too much
    for this model even with 16 agents, cut to batch + data + 8 screens.
- **Screen oracle** depends on the shim license (§3); the batch oracle does not.
- **Run variance:** always have the recorded run ready.
- **Prior art:** FORGE (`ltoscano/forge-carddemo-cobol-to-java`, Apache-2.0)
  migrated CardDemo with agents, GnuCOBOL recordings and about $815 of
  API-equivalent cost. It used a *central orchestrator* and planned waves, with
  "one agent, one issue, one PR". Name it openly: same app, but no orchestrator,
  live, and with the scaling curve.
- **Facts to re-verify before slides:** IBM's share drop after Anthropic's COBOL
  post (Feb 2026), SR 11-7 superseded by SR 26-2 (Apr 2026), Red Hat AI 3.6 /
  OpenShell / Agent Sandbox status (Tech Preview), the Citi and Goldman agent
  counts, and AWS Transform's parallel build agent (preview).
- **Positioning:** Red Hat is part of IBM. Present Agensh as complementary to
  IBM Bob.
- **The gateway key** was shared in a chat transcript: rotate it after the demo.

## 10. Why this beats other demos

| | Their approach | This demo |
|---|---|---|
| AWS Transform build agent | Central planner, AWS SaaS | No orchestrator, on the bank's own OpenShift |
| FORGE (CardDemo) | Orchestrated waves, assigned issues | Roles and the split emerge; live scaling curve |
| Microsoft Starforge | Fixed agent roles | Different jobs emerge from one shared instruction |
| Devin fleets | Independent agents | Agents review, test and correct each other |
| Google Dual Run | Evidence at the end | Evidence on every merge, plus a dual-run finale |

**One line: watch a team of AI agents nobody manages take a bank's mainframe
app apart, split up the jobs themselves, and rebuild it on OpenShift without
losing a cent.**
