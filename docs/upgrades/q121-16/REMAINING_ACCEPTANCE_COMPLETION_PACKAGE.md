# Remaining Acceptance Completion Package

**Current overlay (2026-11-14):** Packet A V2 closed in its approved bounded
scope. Packet B source/contract work is now owner-approved and executed:
[current report](PACKET_B_SOURCE_REPORT.md),98cold parentPASS; actual shared
coordinator/FX/funding/replay remainHELD. FX admission preparation is approved
and complete, HTTPnotstarted. Packets C/D remain separately owned; no automatic
finance/build/network/CI/release grant is inferred. The proposal and older
time-specific Packet A source note below are preserved as history.

**Historical source checkpoint: PACKET_A_SOURCE_GATES_PASS / NATIVE_NOT_RUN / OTHER_PACKETS_DESIGN_ONLY.**
The owner subsequently approved Packet A contract/source only. Its
[source result](../q121-16-5/PACKET_A_SOURCE_REPORT.md) records302purePASS and
architecturePASS after approved recovery; the original fixtureFAIL is retained,
Rust/native NOT_RUN, with fixture recovery and scratch cleanup complete. The remaining
design text below is the preserved proposal, not blanket implementation/runtime
authority; [the frozen source contract](../q121-16-5/PACKET_A_RESPONSE_CONTRACT.md)
records actual fields and clock limitations. Packet B--D remain unactivated.
The owner kept the software targets and performance gates, approved preparing
this package, and limited unobserved fidelity claims. This is an ordered child
work plan under existing16.5--16.8, not four new phases, a renewed goal or a
blanket native/build grant. [Current status](CURRENT_ACCEPTANCE_STATUS.md) and
[unified plan](../../../upgrade/implement.md#q121-followup-acceptance) retain
the authoritative decisions and already-completed work.

## Common Rules

- Do not rerun completed P-TA, P-EXEC or the two installed consumer rosters.
  Reuse by contract/source/artifact identity, not version string. A future
  production patch requires an explicit invalidation map and only affected
  requalification, separately admitted; this is not an automatic retry grant.
- Do not reopen16.4's accepted activity/lifecycle/data dispositions. Strict
  sequence, true queue/ack latency, empirical cost calibration and venue-native
  RFQ/spread remain BLOCKED/unclaimed for this release scope. No downloads.
- Reuse canonical account, scheduler, order/algorithm state machines, shared
  request/plan/transport/result services, APF reducers and artifact codecs.
  No new endpoint, second account engine, arbitrary status-injection hook or
  weighted standalone-equity proxy. Domain-specific timing stays explicit.
- Complete constructors/schema/cold-positive/negative/writer tests before
  native launch. Reuse the qualified publisher, retention and owner guards;
  freeze all authors' source before pins, not while a lane is running. Save
  full outputs before assertions; guard/failure keeps packets, debit and costs.
- Every new run needs exact inputs, expected amounts/clocks/IDs, source/wheel
  hashes, output bounds or a separately approved measured-output contract,
  attempt roster, resource forecast and cleanup inventory. The old768-bar
  measured-output exception is not authorization for a different fixture.
- One heavy worker/numeric thread; source tests proposalRSS512MiB, native or
  build proposalRSS2GiB, disk>=5GiB plus incremental peak, RAMavailable>=512MiB.
  Preserve every old budget/failure. The packet ceilings below are proposals,
  not forecasts, elapsed-time promises or activated grants.

## Packet A - Exact Parent Report And Lifecycle Boundaries

**Owner/goal:**16.5, R01, Q121-08/10/11/16. Prove the literalG01/P04,
G02/P05 and G03/P06 states instead of substituting D01N.
**Entry:** original [literal traces](../q121-16-5/parent_package_expected_traces.json),
[public-ingress restrictions](../q121-16-5/G_REQUEST_ORACLE_ADMISSION.md),
[order bundle](../../../src/quantbt/core/order_execution.py),
[algorithm policy](../../../src/quantbt/core/order_algorithms.py).
**Guide:** [08](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-08),
[10](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-10),
[11](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-11).

**Preferred contract for review, not yet approved API:**

1. Extend the existing versioned order-event ingress with authoritative
   business-response facts and report-frontier audit, if no existing compatible
   surface can express them. Bind response to actual command/order/revision,
   source identity, economic/effective/available/client-received clocks and
   exactly-once identity. Synthetic modeled venue responses are labeled so.
   A fact cannot create a fill, overwrite accepted financial history or invoke
   arbitrary Rust callbacks. Do not remove the current recorded-report/matching
   guard or treat a zero-fill notice as rejection/expiry.
2. Place rejection releases only its actual remaining reservation; cancel
   rejection preserves executable leaves and pending obligation. Freeze the
   opt-in venue-response/ack locus explicitly before implementation: current
   synthetic/default ack semantics stay unchanged, no retroactive cancellation
   of an already committed fill, and no silent success without required facts.
3. Add independent protective-child expiry only through an additive explicit
   policy field/contract. Default remains parentGTD; the proposed early expiry
   must respect creation/effect/parent deadlines and existing bounded retry
   policy. No new permanent retry-suppression or forced-market behavior.
4. Capture immutable actor/order/account observations immediately after the
   committed report and before the next decision as a named phase frontier.
   This is not stopping the runner early or changing event ordering. Preserve
   subsequent decisions in the same full trace; actual/known clocks stay distinct.
5. New capability/schema negotiation must reject an old native wheel before
   mutation. Freeze typed fields and the transition table at source entry;
   owner approval of the new semantics below is required before source changes.
   Keeping the targets did not itself approve these new semantics.

**Proposed response/clock table for that next approval:** default/native response
behavior is unchanged. Opt-in declared business responses control only named
commands; all other commands retain the existing model. Such facts are a
declared modeled venue input, never historical venue evidence or a strategy's
permission to invent fills. The strategy sees only delivered facts, not the
future response schedule. Every selected command has a defined response;
missing/contradictory IDs or outcome facts fail or leave an explicit pending
state, never silently succeed. Native price/lot/risk validation still runs:
a locally rejected order cannot be relabeled as a later venue rejection.

| Case | Dispatch/authority | Committed observation frontier |
|---|---|---|
|P04 |Locally admissible stop6 dispatched4; declared business rejection effective/available/received5, no fills. The selected command does not become fill-eligible before acceptance. |After rejection/account reservation release and actor report application, before next decision5; preserve TP4/free6 and all later retries. |
|P05 |Accepted stop6 uses explicit childGTD5, parentGTD100; native expiry ordering, no forged external expiry status. |After actual expiry/report application, before next decision5; cancellation or a filled stop does not qualify. |
|P06 |Selected TPcancel requested5 remains pending/executable until negative response received6; rejection does not remove TP2. Existing corrective stop cancel stays effective8. |Keep post-report/pre-decision observation plus the post-corrective-dispatch6 frontier required by P06; preserve stop3pending and later effects, do not force all cases into one phase. |

Business responses contain no invented fill/fee/posting quantities. Full native
state remains canonical. Contradiction, duplicate/revision and partial/late-fill
handling must use existing lifecycle rules and explicit errors, not overwrite
committed economics. This proposed contract still needs the owner's next approval.

**Expected traces:** P04at5 hasQ1000/A10, TP4working/free6, rejected unfilled
stop6; P05at5 has the same amounts but genuine accepted-then-expired stop6 and
parentdeadline100; P06at6 hasQ1502/A5, TP2executable, stop3cancel-pending until8,
Incomplete/KNOWN_CANCEL_REJECTED. Preserve all exact original quantities,
financial postings, joins, masks, clocks and subsequent retry obligations.
**Tests:** tiny source/Rust goldens; wrong/duplicate/contradictory response IDs,
future availability, out-of-order/revision, fill-before-reject conflict,
cancel-pending late fill, defaults/handshake/rollback/ownership negatives.
Then source-qualified cold positive packets, exact public/native witnesses and
suffix mutation comparisons at the named frontier. Do not call oracle-mutation
tests alone proof of engine causality.
**Admission proposal:** source implementation/pure qualification60m/600command s,
new retained<=32MiB/scratch<=64MiB. Native roster proposal at most3literal
accounts plus3suffix variants, not activated; default requalification gaps
must be listed before any grant, no hidden extra account. A native build has
its own forecast/source seal; do not stage the old wheel as new capability.
Rust tests are written in the source packet; compiling/running them and native
build/qualification need that separate admission, not a hidden source-only build.
**Exit:** exact public source/artifact/trace proof for each tuple or a retained
named failure; no equivalent-terminal-balance substitution. D01N remains a
separate historical model witness. **Deliverable:** transition contract,
immutable case manifest, direct evidence joins and full source/runtime ledger.
**Cleanup/rollback:** exact reviewed scratch only; new contract opt-in/default
compatibility preserved, old artifacts/FAILs kept. No feature promotion by cleanup.

## Packet B - Joint APF Execution And Domain Output Coverage

**Owner/goal:**16.6, R03/R07, Q121-13/14/15. Execute the registered common-capital
question and show results through the existing canonical APF/report services.
**Entry:** actual archive/rights and four annual views already PASS; the
coordinator and numeraire are still absent, not mocked away.
**Guide:** [14](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-14),
[frozen N03 recipe](NIGHT_EXECUTION_PACKAGE_2026_11_13.md#n03-fixed-apf-research-protocol).

**Contract/work:** identify or implement the minimal existing-engine policy
composition adapter preserving per-sleeve ownership, actual fills, TA brackets,
carry hedge/feedback, finite shared cash/debt/reserves and deterministic priority.
Do not let carry claim TA inventory as its own hedge. Opening common capital
20000USDT is not two independent20000wallets. Historical TAUSD/carryUSDT require
an admitted FX/numeraire witness; if missing, request that exact dependency and
retain HOLD. No assumed stablecoin peg, relabeling old accounts or silent policy
proxy. A newly modeled conversion or changed currency/recipe needs approval.

Keep train2022/evaluation2023,365days each, reviewed/exploratory role, earlier
causal preload and all original economics. P0=P-CARRY; candidate=P-TA; weights
0/5/10%. Pcash leaves that allocation cash; Pnew deploys it to the candidate.
At5%, incumbent/candidate entry caps1900/100; at10%,1800/200. These are budgets,
not guaranteed fills. Preplace10 aliases Pnew10 under the frozen mandate:
at most5unique replays, not a sixth independent replacement result. Recompute
state-dependent intents in the actual shared account; no curve addition or
stale command-tape reuse. No extra borrow, double cost or target after-the-fact.

**Tests/measurement:** literal money/ownership/hedge oracles and pure scheduler
tests first; then committed prefixes, missing/stale FX and flow handling,
contention/late-fill/residual behavior and exact NAV/TWR boundary controls.
Use actual daily net simple returns. Keep three registered contrasts, mean
0.5bps/day hurdle, DD+2pp/ES+0.2pp margins,8-day paired blocks/16384draws/
seed731/family9/95%, conditional-on-frozen-fit label and support rules. Missing
data stays invalid/INCONCLUSIVE, negative contribution may still qualify software.

**Output work:** inventory required presets against N03 and the new installed
96figure/76export evidence; do not rerender covered figures. For genuinely
uncovered presets use the same canonical view-data and public plot API, fixed
desktop/mobile dimensions, light/dark, PNG/SVG/PDF. Check artist values/masks,
long labels/missing panels, nonblank/layout and unchanged account/service work.
**Admission proposal:** source/contract60m/600s, retained<=32MiB/scratch<=64MiB;
five unique joint replays only after FX/coordinator/writer and measured full
output/runtime forecasts pass. No data fetch, replay or rendering activated here.
**Exit/deliverable:** actual joint-replay nine-coordinate results with support,
decision explanation, domain-preset coverage matrix and independent oracles;
no screen-to-execution promotion. **Cleanup/rollback:** keep archives, exact
returns and every failure; no automatic allocator/capital/default changes.

## Packet C - Actual Work, Mode1, Carry Reuse And Sustained Resources

**Owner/goal:**16.7, R04/R05/R06/R07. Close support gaps before performance
claims; retain all old samples and verdicts.
**Entry:** [counter contract](ACTUAL_WORK_TELEMETRY_CONTRACT.md),
[17-cell report](N04_FINAL_PERFORMANCE_REPORT.md),
[read-only work audit](NIGHT_REMAINING_WORK_AUDIT.md).
**Guide:** [15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[16.7](../../../upgrade/implement.md#q121-16-7).

**Telemetry:** bind the six already-defined counters to actual dispatch/
execution owners, not requested lengths. Reuse the existing WFO scheduler,
endpoint/scorer and financial delegate stats, extending versioned typed results
only where needed. Count leaf invocation IDs and roles once, include attempted
failed/partial work, separate proposals from finance, freeze before reset and
subtract continuous-session baselines. No global mutable counter/account/RNG
sharing. An unknown backend counter stays UNAVAILABLE, not0; absent callback
semantics may be NOT_APPLICABLE only by contract. Default off/retention/API
compatibility and actual overhead require tests/measurement, not a zero-cost
promise. If a Rust owner needs new counters, admit that native source/build too.

**Qualification:** exact tiny counts, duplicate leaf/parent double-count,
failed invocation, cache hit, label/observer/replay/deployment roles, reset,
cancel/poison and immutable/copy tests; raw account/objective/RNG parity. Check
the complete expected leaf roster, not only a mathematically valid subset.
Historical420rows cannot acquire invented counters. Any B0/B1 producer gap
must be resolved or left unsupported in the new protocol; never pretend a
patched/instrumented baseline is the untouched published B0. Work-validation
profiling and uninstrumented timing samples have separate identities.

**Mode1:** use the permitted fixed fixture/call graph to locate preparation,
score/FFI/reduction cost; no optimizer tournament or Ridge/loss retune. Permit
only an evidenced hotspot after parity. Register new affected measurements
before running,20warm pairs/3warmups/5fresh cold, original16384draw/seed731
timing contract and p50<=1.05/p95<=1.10/RSS<=1.10. Do not relabel old6PASS/
28INCONCLUSIVE or remove slower points. Invalidation determines which other
cells need fresh evidence; do not rerun all17by default or assume all remain valid.

**Carry reuse before launch:** compare16.3/N04 source, market/rate/profile,
recipe, schedule730D/monthly/28folds/128attempts/seed731, pruning, Ridge,
account continuity, objectives, retention and actual work ledger. List matches
and invalidating deltas. Same version/equity is insufficient. A reuse certificate
must cover the actual required fresh/current-source claim; otherwise retain
NOT_RUN and request a new measured forecast using saved fixed params, not new
optimizer proposals. No forecast from old37313.792709s is treated as a current
ETA; no horizon/trial/label reduction or fake full-WFO checkpoint. P-TA and
other completed studies are not restarted.

**Soak:** first map existing reset/cancel/retention/ownership witnesses. Register
only uncovered repeated-use paths, ownership baselines, repetitions/checkpoints,
RSS/FD/worker plateau thresholds and same retained outputs before measurements;
do not infer soak from a single peakRSS or choose a threshold after the ramp.
**Admission proposal:** source/feasibility60m/600s, retained<=32MiB/scratch64MiB.
Work-profile, benchmark/soak and any full carry study need independent finite
measured admissions; no old12h/6h/900s clock renewed. **Exit/deliverable:** actual
counter support, cause/ablation and supported performance disposition, carry
reuse-or-run decision and named sustained-lifetime proof. A retained regression
is not PASS; no owner exception has been granted. **Cleanup/rollback:** one
measured hotspot per commit, exact inactive scratch; no scientific/default change.

## Packet D - Final Evidence And Artifact Handoff

**Owner/goal:**16.8, R08. Close only the scope actually completed after A--C.
**Guide:** [16](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16),
[43.4](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-phase-binding).
**Work/tests:** reconcile all applicable original310records/96WPs to direct
current source/public/artifact witnesses or precise owner decisions. Preserve
issue68--72 and closed30/41 regressions, report/API/README/rollback links and
unavailable profile guards. No blanket coverage from suite counts.

After relevant production-source freeze, reuse unchanged artifacts or produce
each changed artifact once per freeze; do not rebuild native for docs-only
changes. Preserve old artifacts in distinct sealed roots. Source changes
invalidate only related certificates, but an artifact hash change requires
fresh exact installation for affected installed claims. Register that roster
before launch; do not automatically rerun the completed consumer package or
financial studies. Validate origin/RECORD/schema/capability mismatch/privacy,
then affected examples, full save-first custody and host cleanup.
**Admission proposal:** final metadata30m/120s/256KiB; builds/targets need actual
incremental disk forecast+5GiB, dependency inventory and a separate approved
command/artifact/consumer roster. Old exceptions and budgets remain historical.
**Exit:** no known unresolved in-scope correctness defect; every mandatory
retained target has supported disposition. Data/fidelity R02 stays explicitly
BLOCKED/unclaimed, never PASS. Independent review, signed-off matrix, exact
artifact/cleanup index and owner handoff precede remote approval.
**Limits/rollback:** Ubuntu22.04/24.04 xCPython3.11--3.13, portable manylinux
producer qualification, merge/tag/publication and public consumer proof are
subsequent separately approved steps. No publication or production activation.

## Next Approval

Review Packet A's proposed business-response/ack-locus, independent-child
expiry and report-frontier semantics before source implementation. Then seal
the exact source-test/compatibility/admission roster. Packets B/C may prepare
disjoint source designs without mutating a sealed worker; no financial/build
transition occurs merely because this planning document exists. The owner
has approved keeping these targets and gates, not every proposed API above.
