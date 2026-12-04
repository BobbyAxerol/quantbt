# Q121-15 Acceptance Coverage

Status: **source-scope reconciled; performance owner review**, not a phase
exit or release certificate. This documentation-only review ran no tests,
imports, builds, benchmarks or hash verifier. Main measurements continue in
their separate serial lane. The detailed requirement-to-test/proof index is
[acceptance_coverage.json](acceptance_coverage.json).

Authority: [guide Phase15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
guide sections 20.9/20.10, the R121/A121 register in chapter 34 and V1.4
sections 40.6/41.6/42.7.
Read alongside [boundaries](qualification_boundaries.md),
[exact source scope](source_authority_changes_v4.json),
[route map](ecosystem_route_conformance.json),
[causal map](wfo_causal_no_regression.json) and
[retention witnesses](audit_retention_parity.json).

## Reading The Evidence

`SCOPED` below means executed source witnesses at the stated contract only.
`PARTIAL` names a missing qualification slice, not automatically a runtime bug.
Proof keys resolve to exact receipt/JUnit/pin paths in the JSON. Individual
passing cases in `wfo_failed` or `reporting_failed` **do not** make those
commands PASS. Skips/deselections remain unexecuted; counts overlap.

The local `public-final-source-v5/receipt.json` records 128 passing cases;
`native-regression-final/receipt.json` records 1197 passed/two historical skips;
`current-financial-boundaries/receipt.json` records 198 passed. These are local
paths under `.maturin/q121-15/attempt-001`, not distributed package resources;
exact references/hashes are retained in the machine-readable evidence index.
Source tests with `installed` in their names are not an
outside-checkout installation certificate. Each receipt covers its captured
source/binary only; historical foundation reuse needs affected-owner review.

## Guide Test Register

| Requirement | Declared witness and retained proof keys | Coverage/limit |
|---|---|---|
| T65 | [typed retention](../../../tests/native_event/test_phase54a5_differential_corpus.py), [actual totals](../../../tests/q12115/test_observed_counters.py); native/boundaries/public5 | SCOPED: financial/decision parity; retained rows are not actual fill totals |
| T68 | [reset/ownership](../../../tests/native_event/test_phase54a5_prepared_cache_boundary.py), [failure reset](../../../tests/native_event/test_q12103_legacy_status.py); native | PARTIAL: liquidation-then-tiny same-runner composition not located (H01) |
| T69 | [public WFO](../../../tests/q12115/test_wfo_contracts.py), [original account rebuild](../../../tests/meta_selection/test_e07_mature.py); public5/mature groups/wfo_failed | SCOPED: fresh evaluation versus original continuous deployment; W3 reset-flat stays separate |
| T70 | [prepared identities](../../../tests/native_event/test_phase54a5_prepared_cache_boundary.py), [fresh reactive policy](../../../tests/apf_q12114/test_native_replay.py); native/public5/reporting_failed | PARTIAL: arbitrary fee/impact/state-sensitive command reuse not established (H02) |
| T71 | [audit-writer test exists](../../../tests/test_perf_06_research_audit.py), [atomic export](../../../tests/q12115/test_domain_views.py); public5/reporting_failed/interrupt | PARTIAL: no mapped current bounded-writer/slow required-flush receipt (H03) |
| T72 | [registered comparison](test_execution_plan.json), [performance report](performance_report.md) | PENDING: complete matched rows, counters, intervals, cold/APF/resource synthesis; null counters remain INCONCLUSIVE (H04) |
| T73 | [actual producer routes](../../../tests/q12115/test_actual_route_rendering.py), [public families](../../../tests/families_q12112/test_public_families.py); public5/native | SCOPED: actual factories/results; helper timings cannot certify different facades/fidelity |
| T74 | Current candidate outside-checkout installed pair | NOT_RUN/NOT_AUTHORIZED: Q121-16; B0 historical install is not B2 proof |
| T75 | [explicit Rust guards](../../../tests/native_event/test_rust_r0_fallback.py), [WFO guard](../../../tests/q12115/test_wfo_contracts.py); native/boundaries/public5 | SCOPED rejection; native-currency financial-request WFO is owner-approved NOT_SUPPORTED, not implemented support |

## R121 And APF Register

| Requirement | Exact test owners / proof keys | Coverage/limit |
|---|---|---|
| R121-01 | [semantic mismatch](../../../tests/native_event/contract/test_phase51b_capability_wheel.py), [Q121 handshake](../../../tests/contracts/test_q121_identity_profiles.py); native | PARTIAL: legacy guard executed; Q121-specific current matrix needs reconciliation (H05) |
| R121-03 | [IR worker determinism](../../../tests/native_event/contract/test_phase53b_native_drivers.py), [actual process samplers](../../../tests/meta_selection/test_c03_schedulers.py); native/safe_process | SCOPED: declared native/scenario/scheduler contracts, not identical adaptive orders across different schedules |
| R121-07 | [fresh/reset](../../../tests/native_event/test_phase52b_ownership_cache_audit.py), exception reset; native | PARTIAL: H01; not full-WFO state recovery |
| R121-09 | [single-input/full-recompute risk](../../../tests/risk_q12107/test_vintages_and_identity.py); boundaries | SCOPED: profile revision/content, mark, FX, interest, reservation, due, commitment |
| R121-12 | Typed profiles/invalid command corpus, [failure prefix](../../../tests/accounting_q12104/test_native_oracles.py); native/boundaries/public5 | SCOPED: no audit replay to invent missing data |
| R121-13 | [Mode1/4/5 roles/lineage](../../../tests/q12115/test_wfo_contracts.py), [Mode5 public calibration](../../../tests/mode5/test_public_calibration.py), mature matrices | SCOPED: fixed and adaptive source controls distinguished from small timing fixtures; unsupported financial WFO excluded |
| R121-14 | Prepared IR/native rows, [APF authorized reuse](../../../tests/q12115/test_apf_work_reuse.py); native/public5 | PARTIAL: functional reuse does not replace missing comparator work totals/final costs (H04) |
| R121-16 | [cancel/deadline FFI](../../../tests/native_event/test_q12103_ffi.py), [controller cancellation](../../../tests/q12115/test_benchmark_interrupt.py), atomic exports | PARTIAL: H03/H04; no OS-OOM or durable worker-crash survival claim |
| A121-19 | [actual shared replay/capital-sensitive policy](../../../tests/apf_q12114/test_native_replay.py), [joint risk](../../../tests/packages_q12111/test_joint_risk_atomic.py); reporting_failed/native/boundaries | Named APF cases passed inside failed parent command. Joint one fill/NAV9900 versus independent two fills/NAV9800; no impact/venue calibration claim |
| A121-24 | [cold report reauthorization](../../../tests/q12115/test_wfo_contracts.py), actual APF rendering, [immutable exports](../../../tests/apf_q12114/test_research.py); public5/reporting_failed | SCOPED read-only/report-score isolation, not a full installed folder/portal certificate |

## V1.4 Named Requirements

| Requirement | Witness / proof keys | Coverage/limit |
|---|---|---|
| CAU-01 | Public causal prefix mutation; mature scalar/package/intrabar/event/v3; native parent suffix mutation | SCOPED: permitted prefix and clocks, not global/full-development causal relabeling |
| CAU-02 | v3 next-open, actual pre-close volume guard; native/boundaries/historical_clock | PARTIAL: current generic bar-open H/L/C/V getter control not located (H06) |
| CAU-06 | [late funding/actual lots](../../../tests/families_q12112/test_late_entitlement.py), future funding mutation; native/mature groups | PARTIAL: cash-posting parity is not final-versus-estimated funding signal visibility (H06) |
| CAU-08 | Prefix-fitted ratio and unavailable/future model/label rejection; native/mature groups | SCOPED: supported Ridge preprocessing and ratio vintages, not arbitrary fitted surfaces/impact |
| CAU-09 | [readiness/frontier](../../../tests/meta_selection/test_qms05_public.py), [actual v3 activation](../../../tests/meta_selection/test_e08_v3_mature.py); wfo_failed/v3_mature | SCOPED: sealed-before-forward and no backdating |
| CAU-10 | [mature-label rights](../../../tests/meta_selection/test_pre_e06_02_conformance.py); mature groups | SCOPED: existing origin/availability contract, not generic supervised purge/embargo |
| CAU-11 | Fixed causal schedules and historical physical activation frontier | PARTIAL: dynamic-refit/namespace-only direct witness not located (H07) |
| CAU-13 | Prepared/APF/risk identity plus fresh capital-sensitive policy | PARTIAL: H02; not an arbitrary strategy-state cache certificate |
| CAU-14 | IR worker determinism, off/shadow RNG, [exact sampler continuation](../../../tests/meta_selection/test_c04_continuation.py); native/safe_process/wfo_failed/mature groups | SCOPED: same declared scheduler and supported continuation, not seed-only account recovery |
| ECO-01 | Actual public producer/family/parent routes; public5/native/boundaries | SCOPED: financial authority and source mapping; renderer is not an accounting oracle |
| ECO-02 | [Direct target-units/event oracle](../../../tests/native_event/contract/test_phase54b3_portfolio_package_promotion.py); native | SCOPED: two-symbol close, same fees/slippage, funding off, six fills; not arbitrary facade/timing/funding fidelity |
| ECO-03 | Actual callback feedback, owned FFI views and cancellation wake; native/boundaries/mature groups | SCOPED: Python policy remains Python; no arbitrary strategy compilation claim |
| ECO-05 | Legacy semantic/capability guards; native/boundaries | PARTIAL: H05; installed half remains Q121-16 NOT_RUN |
| ECO-06 | Mode1/4/5 roles, attempts/pruning, selected replay and ledgers; public5/wfo_failed/mature groups | SCOPED software behavior, not alpha economics or new financial WFO support |
| ECO-07 | Actual diagnostics-first Mode5, four recipes, stale-binding rejection; public5/safe_process/wfo_failed | SCOPED reuse/recipe integrity; no sampler superiority claim |
| ECO-08 | Current synthetic availability/depth controls; [manifest/units/UTC owners](../../../tests/contracts/test_q121_data.py) | PARTIAL: current loader/manifest proof reconciliation missing (H08); no new observed calibration |
| ACC-05 | [opaque in-process checkpoint](../../../tests/native_event/test_q12103_checkpoint.py), separate sampler checkpoint; native/wfo_failed | SCOPED certified driver/session only; not all new financial product states or durable full-WFO restore |
| ACC-06 | Prefix checkpoint, generated posting reconciliation and no duplicate funding deliveries | SCOPED supported prefix/posting contract; no invented NAV history or terminal close |
| ACC-07 | Score/compact/audit pilots, required actual totals/status; native/boundaries/public5 | SCOPED; unavailable historical work counters do not become zero |
| ACC-08 | Cancellation/deadline/atomic export and retained resource failures | PARTIAL: H03/H04; required-flush/OOM gaps stay visible |
| ACC-11 | [exact source guards](../../../tests/q12115/test_source_scope.py), cache/risk mutation; public5/native/boundaries | PARTIAL across full requirement: source successor evidence exists, final installed artifacts unapproved/NOT_RUN |

## Actionable Omissions

H01/H02/H03/H05/H06/H07/H08 in the JSON identify **qualification slices
not located**, not newly established accounting defects. First reconcile exact
existing source-owner evidence; only the main lane may register a focused test
if needed. In particular, audit publication is not equivalent to audit writer
backpressure, and a scheduler clock is not a dynamic model-refit witness.

H04 is known main-task work: finish the registered measurements and resource/
cleanup receipts, keep actual-counter-unavailable rows INCONCLUSIVE, then seek
owner disposition where gates remain unmet or inconclusive. The prospective
[96 MiB retention amendment](retention_amendment_v2.json) does not change the
old 64 MiB failed receipt into PASS. No work or approval for Q121-16, CI or release
is created by this mapping.

## Executed Reconciliation Addendum

The original missing-witness inventory above is retained. Main subsequently
executed `acceptance-composition-current` (14PASS),
`acceptance-final-reconciliation` (16PASS, overlapping) and
`q121-data-handshake-current` (321PASS/one explicitly deselected old-install
case). These are current source witnesses, not an installed candidate proof.

| Review item | Current disposition |
|---|---|
| H01 | Dict and typed adapters: liquidation -> reset -> tiny run matches fresh; equity999.9, IM20, position1. Old output remains unchanged. |
| H02 | Fresh policy on reused immutable preparation repeats exactly; fee and slippage shocks change decisions and actual early positions. Existing template-content/foreign-owner checks stay in force. No arbitrary external cache certificate. |
| H03 | Synchronous slow hook cannot publish/commit before returning; full/failing/canceled sinks keep truthful prefixes/failure. No disk fsync, crash durability or OS-OOM survival claim. |
| H04 | All 17 warm rows have 20 pairs; all 17 cold rows have five samples/arm; APF complete. Seven warm comparisons PASS, 27 INCONCLUSIVE; no threshold waived. Cleanup has its own receipt. |
| H05/H08 | Current numeric/data/profile/handshake matrix PASS. Published-old-extension-specific case is not executed on a private new binary and is not counted PASS. |
| H06 | Generic public callback is bar-close, not a built-in bar-open/funding-forecast signal service. Causal-clock/data-availability proofs remain scoped to their actual contracts. |
| H07 | Built-in `dynamic_refit`/`namespace_only` schedules reject explicitly. Existing fixed schedules and mature Ridge do not certify an unexposed dynamic trigger API. |

The JSON `current_reconciliation` block is the machine-readable overlay.
Original broad register wording is not relabeled blanket PASS; installed
qualification remains Q121-16, unapproved/NOT_RUN.
