# Q121-16.5 Contract And Admission Preparation

11 November 2026, Asia/Saigon.
**PREPARATION_COMPLETE / CONTRACT_REVIEW_REQUIRED / PILOT_NOT_ADMITTED**.

## Authority And Baseline

The owner approved starting [Q121-16.5](../../../upgrade/implement.md#q121-16-5),
beginning with contracts and admission before pilots. This approval does not
authorize a new account, native import/restore/build, data download, calibration
fit, optimizer, CI, push or publication. This document does not silently activate
the proposed successor stages below.

Read guide [08](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-08),
[09](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-09),
[10](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-10),
[11](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-11),
[37-43](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-handoff)
and [data companion sections6/11/13/15](../../../upgrade/QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md).
Keep its three evidence axes independent.

Base `9811096d63c3737c6d5b7b17ff241e4955edcca7`, branch
`feat/v1.2.1-economics-apf`; source core1.2.1/native0.4.4, API0.4/ABI0.5.
The [16.4 bounded disposition](../q121-16-4/FINAL_ACCEPTANCE_REPORT.md) stands;
D01/D02 and old insufficient/BLOCKED profiles are not reopened or promoted.
Its122 new attempted requests and63 prior intents are not a new16.5 allowance.

Preserve the owner's unrelated plan hunk. Current native wheel SHA256:
`b9615a853a8345dc1ce0794e1a940658942fb6af46303a00e01782198b19ae0b`.
This is a retained candidate, not imported/installed in this preparation.
Changes to Rust, model, fee, clocks or policy invalidate affected runtime proofs.

## Existing Contracts To Preserve

1. One CarrySession/financial ledger owns money, matching, reservations and
   depletion. Algorithms/packages own task intent, not a second account engine.
2. Immutable book facts may be shared; consumption, queue, orders, debt, policy
   and RNG state are scenario-local. Same-run competing parents share liquidity.
3. Snapshot/absolute/delta have declared sequence/reset semantics. Duplicate
   snapshot is not replenishment. A gap invalidates matching until valid reset;
   no reconstructed continuity or invented liquidity outside the known band.
4. Resolve BBO at declared decision/submit/arrival frontier. Level5 means five
   distinct eligible prices, not queue rank. Missing/stale levels reject.
5. Client-known and physical execution clocks differ. Decisions cannot use an
   unreceived fill/quote; cancel-pending commitments remain until effective.
6. Fill-OCO and trigger-OCO already exist and remain different. Protection uses
   actual eligible fills; triggering a stop-limit does not guarantee a fill.
7. Chase/slicing/TWAP use explicit action/deadline budgets, actual fills and
   released leaves. No implicit market remainder, rollback of independent fills
   or removal of outstanding debt at the reporting horizon.
8. Simulated account atomicity, modeled firm-quote matched ratio and settlement
   finality are separate. Independent books/public prints are not RFQ liquidity.
9. Retention changes observable detail only. Score cannot be compared as if it
   had the full audit trace; the requested durable packet is saved before checks.

## Decisions For The Next Source/Pure Stage

These are recommendations, **not yet approved scope reductions or new defaults**.

| ID | Recommended contract | Expected coverage and release impact |
| --- | --- | --- |
| D165-01 | Preserve existing fill/trigger OCO; explicitly report waiting/unprotected quantities on stop reject/expiry or failed sibling cancellation. Only configured bounded recovery may retry; no implicit market or early release. | Test working split TP, partial TP, late fills, cancel failure and deadline. A zero stop fill cannot be called protected. No new OCO enum is needed. |
| D165-02 | Keep the current spot base-fee rejection during the next cold preparation. Before lifting it, separately approve net-acquired ownership, exit fee reserves, per-fill rounding, fee revision and dust oracles. | Guard PASS is not base-fee protection support. This capability stays an open16.5 decision, not silently optional or complete. |
| D165-03 | Qualify disjoint parent/package coexistence on one account first; nested algorithm-owned package legs require explicit ingress/lifecycle design. | Namespace guard or coexistence PASS does not close all ATM-10/LEG-11 combinations. Missing required combinations remain open. |
| D165-04 | Probe official catalogs/schema before acquiring six fixed-calendar windows. Do not fit queue/latency/impact without an eligible independent target. | No current download or empirical calibration grant. Missing targets remain NOT_IDENTIFIABLE, with release-profile impact explicit. |

If net-acquired protection is approved later, the oracle must start with
`owned = gross acquired - actual base fees`, not requested entry quantity.
Exit principal plus its own base-denominated fees must fit actually available
inventory after other committed exits. For example, buy2 BASE less0.002 BASE
fee owns1.998; a0.01 lot grid cannot authorize2 BASE of principal protection.
A1.99 exit also needs a separate check for any exit base fee. This arithmetic
illustration is not an implemented allocation/fee/rebate policy. Negative fees,
minimum fees, partials and revisions require literal cases before activation.

## Observed Data Admission

The inventory is limited to repository handoffs, not all storage on the host.
One historical Binance spot ETHUSDT capture exists on2026-11-06:
14.109791103s acquisition;131 retained book events (one snapshot/130 absolute
updates), ten qualified levels per side within the initial100-level band.
The original209 public trades are a receipt count, **not retained per-trade
payloads or our hypothetical fills**.

Raw payload/index and full normalized proof were removed in approved09cleanup.
Their historical hashes cannot reconstruct missing trades/exchange-time ranges.
Retained monotonic replay offsets are1167892239..14069878950ns; they are not a
new exchange-time dataset. Cross-stream causal ordering is unqualified.
Q121-10 BBO/slicing reuse adds no second window. Hourly bars/funding and daily
option/fixing packs from16.3/16.4 are not observed L2.

[Data manifest](acceptance_data_manifest.json) pins the reusable receipts/facts.
No new windows are admitted. Six disjoint windows over at least three UTC dates
remain required. Recommend six new180-second cells, two per date, keeping the
old slice as a separate historical control:

- Candidate dates:2026-11-04,2026-11-05,2026-11-06.
- UTC start slots:00:00:00 and12:00:00, half-open180-second scoring intervals.
- Bootstrap must precede each start and include every required update to end.
  No concatenation across dates with working orders or queue state.
- These are prospective source-discovery slots, not assertions that archives
  exist. Fix venue/instrument/source/version after catalog review, before bodies
  or outcomes. If unavailable, report BLOCKED and request a replacement design;
  do not silently choose a more favorable interval.
- Partition input depth/size/age covariates before policy outcomes. Natural
  spread/volatility variety is reported, not fabricated by choosing good fills.
  Induced stale/gap/exhaustion branches remain labeled synthetic mutations.
- If a component has a legitimate fit target, first two dates train, third date
  held out. The old reviewed slice is not independent held-out evidence.
- Missing receive clocks stay missing or explicitly modeled. Do not infer
  own-order latency, hidden queue or venue eligibility from public timestamps.

An approved catalog probe would allow at most12 total requests,4MiB aggregate
bodies,512KiB/body and300s total, one worker, HTTPS/read-only/public sources,
no credentials, bypass, automatic retries/redirects or archive downloads.
Source priority is retained Data Layer handoff first, then official Binance
spot catalog consistent with the old cell, then official OKX only if identity/
schema/access can be established. A different source remains a separate profile.

Potential later acquisition ceiling, **not approved now**:64MiB compressed,
256MiB expanded,1.2million normalized events across all six cells; preserve
exact necessary raw slices, checkpoints, normalized facts and provenance.
Before acquisition, reconcile archive container size and retention forecast.
No bulk archive whose minimum required body exceeds admission is fetched.

## Task And Package Acceptance

Six algorithm families are BBO, chase, visible slicing, TWAP, bracket/OCO and
trailing; OCO is not counted as an extra independent seventh algorithm.
Per claimed family:>=100admitted distinct tasks and>=30actual native fill
events over its registered windows. Public trades, benchmarks repeating a task
and guard rejections do not inflate either support count. Also report tasks
with any fill, filled lots/notional, independent window/date support, no-fill,
reject, incomplete and censored outcomes. Many fill chunks do not imply many
independent executions.

Proposed observed roster:20distinct tasks/family/window,120attempted task slots
per family/720total, before seeing outcomes. This is a ceiling proposal, not
assurance that>=100will be admitted or30will fill. Register exact task times,
side/level/size/deadline/latency/fee/locus and input-prefix-dependent size rule
before finance. Guarded or inactive cells keep their original dispositions;
insufficient support requires review, not automatic extension or retuning.
Isolate independent scenarios; a deliberate competition case shares liquidity
and cash internally. Raw/current-rule/modeled execution axes remain separate.

[Coverage matrix](acceptance_coverage_matrix.json) identifies reusable named
tests,24prospective cold cases,12parent-race cells and6composition cells.
Two-lane x eight-stage atomic fault witnesses are inventoried for scoped reuse,
not16new automatic native runs. A final selector audit determines actual new
case counts and affected source invalidation before pilot admission.

## Independent Cost Oracle And Output

For side s=+1buy/-1sell, filled base q_i and actual price p_i, let m_d be decision
mid, m_a arrival mid and b_a best executable arrival quote. For the filled cohort:

`shortfall = sum(q_i * s * (p_i - m_d))`

For one instantaneous taker cohort only, decompose exactly into delay
`Q*s*(m_a-m_d)`, spread `Q*s*(b_a-m_a)` and displayed walk
`sum(q_i*s*(p_i-b_a))`. A long-running parent cannot reuse one arrival quote
and label all subsequent market movement as depth walking.

For child j and fill i, retain task decision mid m_0, child decision mid m_dj,
child arrival mid m_aj and valid pre-match fill-time mid m_fi. The identity is
`p_i-m_0 = (m_dj-m_0) + (m_aj-m_dj) + (m_fi-m_aj) + (p_i-m_fi)`.
Weight each term by `s*q_i`: schedule/reference change, configured transit
movement, waiting movement and execution-price component. For a taker fill,
split only the last term using its actual pre-match best executable b_fi into
spread and displayed walk. For a passive fill, keep the last term as passive
price improvement/concession, not a falsely negative depth walk. Missing
benchmarks yield unavailable components, not zero; FX bridging needs its own
as-of scope before summing across quote currencies.

Fees are independent actual ledger
cashflows in their currency, valued only with valid as-of FX. Costs already
embedded in fill price are not posted a second time. Noncompletion opportunity
cost needs a declared benchmark/horizon and remains separate from fill cost.
Market movement over configured delay is observable conditional on that
modeled delay; it is not measurement of actual command/ack latency.

Exact ticks/lots/count rounding and per-fill fee minima precede a reporting
float view. No tolerance increase to match an inconsistent oracle. Historical
largest-size cost0.0659585spread+1.294494depth=1.3604525USDT is a read-only
prior result; fee0 and delay0 were fixture assumptions, not venue calibration.

Public L2 can support reconstruction and displayed-cost arithmetic. Without
own-order/fill/ack targets, queue, execution latency and additional impact are
NOT_IDENTIFIABLE. Do not train on simulator output then call it empirical
calibration. If targets arrive, freeze fit/evaluation, objective, support, model
units, version and uncertainty before outcomes; changing costs requires fresh
feedback-dependent policy execution, not an old command tape.

Reports/JSON must join original task/order/command/package IDs to clocks,
requested/accepted/filled/leaves, settled/available assets, actual/projected
residual and valid duration. Include rejection reasons, protection waiting/gap,
cost components, source/model/fee/risk revisions, counterfactual assumptions and
missing calibration targets. Chart-ready tables precede rendering; actual
theme/PNG/SVG/PDF checks are not claimed by this preparation.

## Staged Resource Admission And Cleanup

Current grant: metadata/docs only, one serial reader,0financial/native calls,
0test suites/imports of QuantBT/NumPy/ML,0HTTP/builds,0scratch; new retained
metadata<=2MiB, available RAM>=512MiB, free inodes>=10,000, disk>=5GiB+2MiB.
Readback entered with12,909,113,344free bytes,6,205,415free inodes and
6,874,361,856available RAM bytes. These are checkpoints, not launch guarantees.

Proposed next cold stage, requiring owner approval:24explicit contract/preflight
cases,1worker/thread, RSS<=512MiB,<=120s/command and<=600s total including
failures, scratch<=32MiB, new retained<=8MiB, disk>=5GiB+64MiB. Import/selector
audit must prove no native/financial execution. No build/restore/finance.
If the optional catalog probe is approved with it, its separate300s/4MiB cap
also applies and whole-stage retained stays<=8MiB. All request/error costs count.

Pure gates -> source/data identity -> full writer/cold-oracle tests -> fresh
exact-wheel staging/zero-account handshake -> separately approved short pilot
-> measured output/time forecast -> separately approved observed campaign.
A new correctness failure preserves packet/FAIL and stops; no automatic retry.
No study/pilot budget is implied by the prospective720task slots.

Cleanup inventory now contains no scratch or consumers. Future roots must be
freshly registered under `.maturin/q121-16-5/attempt-001/`, not16.4's almost-full
retained lane. No deletion of old raw/evidence/source/artifacts or services.
Retain one immutable normalized pack, reuse input columns and run-local indexes,
stream bounded output, and keep failure branches; performance changes need
matched accounting/execution/policy parity. Native batching is preferred only
when policy semantics match. No speedup or all-calibration PASS is asserted.

## Exit Gates And Next Approval

This preparation exits after strict JSON/link/source-history/artifact readback,
scope review and no-scratch cleanup receipt. It does not close the phase.
[Execution plan](test_execution_plan.json) and [scope axes](certification_scope_matrix.json)
keep domain/native/observed/calibration tests NOT_RUN or historical-only.

Next recommendation: approve D165-01..04 and implementation/sealing of the
bounded cold/source-preflight cases plus metadata-only catalog probe. The case
selectors/inputs/expected assertions are prospective in the execution plan;
the dedicated cold module is not written or certified yet. Execution is gated
by the audited import boundary and sealed source/command roster. Do not select
old public/native modules wholesale: the old base-fee witness explicitly calls
native ingress and is not a cold-only command.
Base-fee activation, nested-leg extension,
archive acquisition, native build and every pilot remain separate approvals.
No16.6,CI,push,merge,tag or publication.
