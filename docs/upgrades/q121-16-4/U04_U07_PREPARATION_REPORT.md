# U04-U07 Request Manifest And Pure Preflight

Date: 10 November 2026 UTC. **SEALED_PURE_PREPARATION_COMPLETE_NATIVE_NOT_RUN**.
Authority: [preparation admission](U04_U07_PREPARATION_ADMISSION.md),
[frozen contracts](SUPPLEMENT_CONTRACTS.md), guide
[account](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-04),
[carry](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-05),
[products](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-06),
[risk](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-07)
and [family integration](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-12).
Q121-16.4 stays **OPEN / NOT_FULL_GUIDE_PASS**.

## Delivered Scope

Prepared **34 immutable typed requests**, exact event/source/sequence clocks,
canonical envelope bytes, required capabilities and literal expected traces.
The existing FinancialExecutionRequestV1 validates exact component types; it
does not certify matching, margin admission or financial outcomes. The existing
content-addressed store seals requests and expectations losslessly. All34 are
rebuilt from the source typed builders and compared byte-for-byte on readback.
No new public JSON decoder, financial engine, Python ledger or endpoint exists.

| Tuple | Cases | Prepared Question / Expected Numbers, Not Observed Outcomes |
|---|---:|---|
| U04 / T58 | 2 | Flat opening, actual SELL intent for one premium call; cash19 must reject, cash20 admit. Scenario mark10 ->30 implies IM20/MM10; admitted cash30 offsets option liability10, NAV20. |
| U05 / T64 | 7 | Pre-receipt prefix, accepted reduce order, one-of-two-lot fill, later deficit, future shock and missing/stale risk marks. Partial NAV4.75, IM5/MM4; later mark15 gives NAV-0.25 and deficits7.75/6.25. Debt and remaining order/fee reserve survive. |
| U06 | 12 | Absolute grace, daily quota, capacity rejection, principal19/20/21, explicit zero/minimum and stale/missing/future terms. Registered accrual0/0/80 counts; principal variants0/0/1; no minimum charge at zero rate. |
| U07 | 13 | W working, rejected X and TOTAL3 amend, TOTAL1 resize fork, actual partial opportunity, fee/risk activation, cancel remainder, fee-only/future forks and four unavailable profiles. Main expected cash24/position1 versus fee-only cash22/position2. |

Proposed runtime outcome categories are25COMPLETE,6RISK_UNAVAILABLE and3
NATIVE_ERROR. **All34 remain NOT_RUN.** COMPLETE means the expected financial
run disposition, not necessarily full order/package completion. For example
U04cash19 expects a completed run with a rejected order, not a fill. Unavailable
is a semantic risk category, not fabricated successful terminal NAV; future
capture must retain an explicit native rejection/partial/error if that is how
the source public transport surfaces it. The three U06 errors have separately
declared source error/committed-partial expectations, never zero substitutes.

## Source And Fixture Decisions

- U04 uses the existing European direct-cash pre-expiry premium profile, not
  the blocked observed expiry-future lifecycle or an opening short snapshot.
- U05 retains client receipt8 for a shock available5. Two lots are requested,
  only one lot of executable capacity is supplied; no full-close shortcut.
  Missing-risk-mark tests the risk frame only, with the physical mark retained
  explicitly; it does not claim an unsupported erase-mark event. Stale-mark
  supplies a real mark observation at11/age0, not a refreshed timestamp at20.
- U06 static principal limit20000 is deliberately above dynamic capacity10000,
  so the one-count rejection targets dynamic capacity, not the static limit.
  Distinct source streams start at sequence0; no invented predecessor event.
  The7ns client receipt delay is retained; carry financial facts are tested on
  their declared economic/availability frontier, not claimed as client actions.
- U07 W is ordinary and X is an actual one-trade package attempted at2, not a
  dummy future/empty package. This permits real W TOTAL amendments without
  violating source rejection of external package-owned namespace amendments.
  A fee-profile change alone is not an actual fee expense. Future updates stay
  in the request but cannot become current profile facts before availability.
- Counts/lots/IDs/clocks are exact. Float comparison reuses existing risk
  support abs1e-8/rel1e-12, not a new/widened epsilon. Fixture arithmetic uses
  the existing independent Fraction equations. No native outputs are read to
  manufacture expected numbers. No new law, risk relaxation or scientific gate.

These are bounded public synthetic requests, not private alpha/market campaigns,
venue calibration, live liquidation or economic performance evidence. Nonlinear
borrow tiers, rolling quotas and relative per-loan grace remain unsupported.

## Executed Pure Gates

**167PASS,0failed/error/skipped**, one final source suite:
46prepared-case checks,30U06checks,42existing independent equations,
26existing blob-store and23packet/boundary tests. New source tests include all
34typed requests, deterministic immutable rebuilds, real order/risk/product
bindings, partial capacity, rejected namespace overlap, mutation input-prefix
equality, exact quota/minimum arithmetic, malformed typed fields, explicit
unknown-rate rejection and forbidden runtime import checks. Input-prefix
equality alone is not a native no-leakage/accounting certificate.

The parent serial worker loads only real pinned contract source modules under
a fail-sticky import/audit boundary. No eager public package initialization,
endpoint/backend/account evaluator/native/JIT/network/process execution. One
disjoint code delegate delivered U06 fixtures/tests and was closed before the
parent ran qualification. No delegate financial work or test was run.

Sealing publishes34request blobs and30deduplicated expectation blobs,
**56,818encoded bytes**. The34financial calls in the manifest are planned,
not authorized or executed. Cold readback checks all serialized typed fields,
not a terminal-only or hand-selected subset.

## Artifact And Evidence Identity

Root `.maturin/q121-16-4/attempt-001/u04-u07-preparation-01/`.
Final entry `execution-entry-01.json` SHA256:
`6b59fce6a880e4228306175a02bd40293a16fa1e42898bf48ccc59617663ce04`.
Proofs: `commands/tests-01/{receipt.json,junit.xml}` and
`commands/seal-01/{preflight.json,case-manifest.json,receipt.json,blobs/}`.
Manifest SHA256:
`b5a7afc5acdb24d6726795cc2876542589b78cb97a0a4f49a55dd711ac8af6cd`.
[Machine summary](u04_u07_preparation_result.json).

Exact retained artifact: quantbt-native0.4.4/CPython3.12/Linux,
`native-wheel-pending-dust/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl`.
Wheel SHA256:
`7b0fc622079364bc9523fb3801eb3fa1d1352c1343afa817bc4c363ac7c1f19c`.
Candidate hash, actual wheel bytes, original successful non-profiling build and
298Rust source pins match. API0.4/ABI0.5 are prior qualified identity metadata;
the future actual module handshake must still check every request capability.
No wheel extraction, restore, import, rebuild or installed-core/native proof.

## Resources, Cleanup And Remaining Gate

Two pure commands cost4.39001773s, maximum childRSS128,808KiB (125.79MiB).
These are preparation timings, not a native throughput/speedup benchmark.
With previous C1/U08 commands, recorded cold qualification is16.65296896s;
entry/custody/cleanup overhead remains separately recorded. Budget ceilings
512MiB/120s-command/600s-cumulative,32MiBscratch,4MiBnew/128MiBphase remain intact.

[Host cleanup](../../maintenance/Q121_16_4_U04_U07_PREPARATION_CLEANUP.md)
checks165hostPIDs,2881oldphasefiles,2260baselinepins,42currentpins and57unchanged
intent slots; only registered inactive pytest scratch is removed. Original
FAILs/logs/JUnit, receipts/artifacts/data/private alphas/envs/services remain.
No code in src/ or rust/, public API, core/accounting/defaults or package pair
was changed. No CI/push/release, D01/D02 waiver,16.5or whole-phase promotion.

Next decision is [native admission proposal](U04_U07_NATIVE_ADMISSION_PROPOSAL.md),
**not executed**. Recommended first tranche is five selected case numbers
1/2/5/10/28 after restore/handshake/writer/cold-oracle gates; the other29 require
later admission. This is a staged safety/output pilot, not rejection of any
case or silent reduction of the34-case obligation.
