# Financial WFO Integration Progress

Status2026-11-08 (Asia/Saigon): **PARTIAL_LOCAL / PHASE_GATE_OPEN**. This is an interim
receipt index, not the final phase certificate or a production support claim.
Only Q121-16.3is authorized. No CI, push, release, publication or16.4activation.

Latest [risk-observation integration](RISK_OBSERVATIONS_REPORT.md): bounded
**LOCAL_PASS**, exact candidate 005, 388 Rust / 1,389 final Python tests PASS.
Explicit committed-price opt-in closes the stale-risk integration blocker;
original 8-hour maximum age and margin/profile rules remain. Six real controls
include full-development activity and independently reconciled realized-close
accounting. Historical [queue/output admission](QUEUE_OUTPUT_ADMISSION_REPORT.md)
stays retained; long command/output and parent empirical gates remain open.

## Current Scope

The explicit typed financial provider/window goes through the existing
`walk_forward(target_mode="event_driven", execution_endpoint=...,
financial_wfo_provider=...)` facade. Ordinary bar windows remain rejected by a
native-currency endpoint. Standalone dispatch is mode-qualified so a WFO config
does not accidentally execute the standalone financial route.

Each candidate/counterfactual builds its declared independent native account.
The final stitched object contains sealed policies, not equity curves; one
provider build executes one original continuous native account. Diagnostics
and deployment have distinct roles. Opening/closing/first-action times are
explicit. No new scheduled decision/order is permitted at closing; received
fill/economic events still commit there. Runtime callbacks cannot bypass the
closing or pre-first-action gate.

Actual request economics/opening state are checked before native mutation;
request/observation signatures bind measurement to its original execution.
The new daily NAV/exact-flow metric and native-fill activity have distinct meta
family identities. Legacy Sharpe, activity, Ridge V1, sampler defaults and label
families are unchanged. Missing metrics are not invented as zero. The current
optimizer scorer fails explicitly for invalid financial outcomes. The separately
owner-approved opt-in prunes only genuine undefined IS variance/sample attempts,
with reason/daily evidence retained and no finite label. Forward, bankruptcy,
valuation/accounting and provenance errors are not waived.

Cold research retention stores original NAV/unit-return samples and, for audit,
original immutable observation/order buffers. It does not reconstruct fills,
allocate daily fees without evidence or call native fill counts closed trades.

## Evidence Index

All paths below are local ignored evidence under
`.maturin/q121-16-3/attempt-001/`. Counts from overlapping invocations are not
added into a phase-wide unique-test total.
Rows are historical invocations: source/current-candidate claims apply to each
recorded run, not automatically to a later changed source. The final rows below
bind the current non-profiling candidate004; candidate002/003remain historical.

| Invocation | Actual result | Scope |
|---|---|---|
| `financial-windows-01` |76PASS | Earlier measurement/window foundation; historical source only. |
| `financial-public-wfo-integration-02` |111PASS,4.66s pytest | Current native integration plus pure measurement/domain controls; peak observed tree RSS238,837,760bytes. |
| `financial-wfo-architecture-03` |PASS | Same source-pin SHA807d648051ff86458cfd7db0151e4dfe1a425f15a690d45b5bd091c32687db99. |
| `hybrid-source-oracles-02` |70PASS,3.94s pytest | Source/parser/ownership tests. TOOL_SCOPE only; not native financial certification. |
| `hybrid-real-pack-admission-01` |Normalization PASS |156archives,37,968perpetual hours,37,929valid spot hours,31missing plus8excluded spot hours;4,746funding calculation records. No financial execution. |
| `financial-mature-causal-runner-04` |3PASS,46.18s wrapper |Actual shared off/shadow/active runner,25monthly synthetic origins,8attempts,90D IS; actual>=12matured origins and exact historical-revision future mutation. Not the real730D/128study. |
| `boundary-source-oracles-01` |137PASS,3.28s pytest |Archive/clock/ownership and supplement restrictions; tools scope only. |
| `boundary-funding-acquisition-02` |PASS,934response bytes |One approved ZIP/checksum;May1closing row rate0.00001865. No signal rights or observed payment/publication claim. Sandbox DNS failure01 remains retained. |
| `public-recipes-and-undefined-02` |109PASS,14.17s pytest |TA policy/reference controls; actual native carry fill/fee/funding/retention;128attempt undefined policy and financial deadline/rule tests. |
| `financial-candidate-full-oracles-03` |223PASS/1FAIL |Expanded source tranche; new continuous-boundary test called the stitch helper without its required index. This failed invocation is not a PASS. |
| `financial-continuous-boundary-04` |1PASS,2.31s pytest |Corrected two-policy witness: partial fills/working reservations and debt survive the boundary; funding uses actual pre-fill short3, not requested999. Final NAV19900.3 matches the literal oracle. |
| `financial-python-source-final-04` |225PASS,51.77s pytest |Expanded complete financial-WFO Python suite before the approved native specialization; unchanged-source receipt,360,660,992bytes peak tree RSS. |
| `public-ta-fixed-pilot-03` |Fixed controls complete,5.93s wrapper |Two valid730Dcontrols preserve the original account hashes; the third retains its typed invalid short TP disposition. Zero optimizer attempts. |
| `public-carry-fixed-pilot-01` |FAIL_RETAINED,300.54s guard |First730Dcontrol did not complete; no completed trial/account inferred from a live worker. |
| `carry-preparation-profile-01` |Preparation-only PASS |730Drequest has25,513carry events,2,918opportunities and730decisions; no execution. |
| `carry-execution-profile-30d-01` |Bounded profile PASS |30Dactual native execution/reduction:2fills,30daily/1,548physical observations. cProfile native adapter1.330s; not a730Dpilot or long-study speedup. |
| `native-observation-rust-oracles-01` |4PASS |1,152 seeded cases plus rollback/share/fee/funding controls on the approved observation specialization. |
| `native-observation-lifecycle-regression-01` |41PASS |Selected original carry/funding/product/NAV lifecycle witnesses. |
| `native-observation-wheel-build-01` |PASS |Offline candidate0020.4.4, exact current Rust pins and wheel/extension binding; not a release artifact certificate. |
| `native-observation-artifact-differential-01` |Correctness PASS |All exposed native fields and complete financial score snapshots match old/new across score/compact/audit.30Dtiming p50 regresses1.002to1.210s; not performance PASS. |
| `public-carry-fixed-pilot-02` |FAIL_RETAINED,300.435s guard |Candidate002also stops before the first730Dcontrol completes; other two controls not reached, long study NOT_ADMITTED. |
| `native-observation-python-regression-01` |498PASS,57.11s pytest |Current candidate002financial WFO/carry/package/order/recorded/observation/tool scope, same source pins as artifact differential. |
| `carry-observation-profile-90d-01` |Bounded profile PASS |VALID90Dmeasurement;2fills,90daily/4,607physical observations; native advance11.286s of12.565s execution/binding. Not a real-study or scheduler-root-cause certificate. |
| `scheduler-rust-profile-90d-01` |Actual Rust profile PASS |Full graph5.732s, admission clone1.770s, dispatch1.009s; nested/inclusive spans are not summed. Profile-only003is not a performance/release candidate. |
| `scheduler-indexed-rust-regression-01` |382PASS |Whole engine unit suite including original scan/clone/graph differential, errors/trace/knowledge, rollback, checkpoint/reset and derived-index checks. |
| `scheduler-default-wheel-build-01` |PASS |Exact current Rust-source/build/wheel binding, default non-profiling candidate004; primary environment unchanged. |
| `scheduler-default-differential-30d-01` |All-output parity PASS |Score/compact/audit and fresh-account determinism; matched p50 execution+reduction1.337to0.199s, bounded control only. |
| `scheduler-default-differential-90d-01` |All-output parity PASS |Same complete snapshots; matched p50 15.849to0.648s, process peak RSS277.56to275.65MB. |
| `public-carry-fixed-pilot-03` |All three730Dcontrols complete |22.43s pilot/25.05s wrapper, original300s guard; one VALID/two ZERO_VARIANCE, explicit null undefined Sharpe, zero optimizer attempts. |
| `scheduler-default-python-regression-01` |500PASS,44.68s pytest |Current004financial WFO/carry/packages/orders/recorded/observation/tool scope, unchanged source; not a long-study economic result. |
| `queue-carry-exit-oracles-01` / `queue-carry-exit-diagnostic-01` |FAIL_RETAINED |Original8hrisk frame causes expected exit/retry requests to reject; actual rejection reasons retained, no optimizer. |
| `queue-carry-exit-oracles-02` |21PASS |Corrected literal exit/retry policy and native known-constant-price accounting; separate stale original-profile witness, not real-profile economic PASS. |
| `queue-output-fixed-controls-02` |Bounded command PASS, admission NOT_ADMITTED |112source/preparation windows,24actual real-data controls; zero optimizer attempts. Independent730Dcash/funding/NAV bridge diff0. |
| `queue-output-reconcile-01` |Reconciliation PASS, admission NOT_ADMITTED |Original receipt/log custody and complete work/storage forecast; no old measurement rewritten or output discarded. |
| `queue-source-python-regression-02` |515PASS,37.56s pytest |Current corrected/versioned sample source with unchanged Rust candidate004; includes history-identity, exit and forecast controls. |
| `risk-observations-rust-01` |388PASS |Current Rust engine, including opt-in repricing/age/rule/missing/future/checkpoint/rollback cases. |
| `risk-observations-native-build-01` / `risk-observations-candidate-01` |Build/binding PASS |New non-profiling source-bound 005, offline, primary environment unchanged. |
| `risk-observations-fx-oracle-02` |158PASS |Source-accurate actual-fill oracle and required-FX/strict transport tests; earlier fixture failure retained. |
| `risk-observations-real-fixed-02` |Six bounded real controls PASS |Full-development 270 fills; first IS 54 fills and all 730 daily NAVs reconcile within original quantum; no optimizer. |
| `risk-observations-public-regression-02` |1389PASS,42.18s pytest |Final financial WFO/carry/packages/orders/strict transport/observation/tool source, exact 005; no phase-wide count sum. |
| `risk-observations-architecture-01` |Architecture PASS |Same final source pins; no threshold increase. |

The initial hybrid snapshot ordering failure and initial public-dispatch/test
fixture failures remain `FAIL_RETAINED`. Passing successors do not rewrite them.
Those earlier invocations used exact reused16.2candidate004 after native-source/
hash matching. The owner then approved the narrow FX/mark specialization and
local candidate002 build in [its separate registration](observation_specialization.md).
The new build/parity outcome must have its own receipt; the old candidate is
historical rather than a current-source certificate after Rust changes.
No primary environment modification is authorized.
See the [complete specialization result and measured limits](OBSERVATION_SPECIALIZATION_REPORT.md).
Its negative timings and old guard failures remain unchanged. The owner-approved
successor [scheduler/transaction result](SCHEDULER_TRANSACTION_REPORT.md) closes
this fixed-pilot runtime blocker, not the remaining long-study/phase gates.

## Real Data Rights

The owner-approved hybrid policy retains original archives and blocked strict
fact review. `hybrid-real-pack-v1.json` is a successor normalization receipt,
not a replacement raw-data PASS. Numeric normalized storage is5,958,168bytes.
Funding calculation time is not an observed publication/payment clock. Rules,
availability, fees, credit and applicable valuation remain declared recipe inputs.

Prefix numeric identity is separate from full-month archive custody identity:
future rows in a monthly ZIP cannot change an earlier feature/RNG identity.
Spot gaps remain sparse/reason-coded; no repaired timestamps, fabricated bars,
implicit stablecoin peg or forward-filled financial valuation is authorized.

## Still Open Before Q121-16.3 Exit

- Registered real-study/mature support and complete final-source qualification;
  the new bounded committed-risk proof does not itself complete those studies.
- Complete lossless writer/output and command-time admission within approved
  limits, or owner-approved amendments. Current64MiB/900s limits are not raised.
- Remaining mature mutation axes and real-study support; the synthetic mature
  software witness above does not certify the pending public-alpha economics.
- Same-contract mode/schedule/sampler/continuation qualification; financial
  Mode2and non-scalar meta Mode1remain unsupported. W3 remains reset-flat.
- Exact P-TA/P-CARRY recipes/ranges and the funding-clock clarification are
  owner-approved; fixed runtime controls completed, but finish queue/output
  forecast and actual activity/support admission,
  then registered128attempts/fold and representative256attempt Mode5control.
- Native state carry/accounting witnesses with obligations, shared prepared
  ownership and the complete researcher report; no terminal-equity-only claim.
- Current final-source successor qualification, regression, source/privacy
  readback, host-verified cleanup and phase closeout receipt.

The observation round has its own [terminal cleanup](../../maintenance/Q121_16_3_OBSERVATION_CLEANUP.md)
and verified exact-wheel staging restoration proof. This closes that round's
operational inventory, not the parent phase or its unresolved performance and
real-study gates. No long optimizer queue was started.
The later [scheduler round cleanup](../../maintenance/Q121_16_3_SCHEDULER_CLEANUP.md)
also passes exact-wheel restoration and two host-verified removals, preserving
all5,010terminal protected references and recovering174.71MiB across cleanup
actions. The fixed-pilot runtime blocker is now resolved; parent empirical and
long-queue admission gates remain open as detailed above.

Initial meta financial calendar support is explicit hourly01:00..00:00full UTC
days. Misaligned shards are rejected before search, not rounded. Simple opening-
effective gross completion-risk profiles have an explicit nominal projection;
dated marks/FX stay in the exact request witness. Effective fee/definition,
autonomous algorithm/package/liquidity and advanced risk/product families reject
before mutation until they have a qualified projection and boundary policy.
Diagnostics-first Mode5financial metric projection remains unsupported. These
limits are not certified merely by standalone transport or a passing tiny test.
