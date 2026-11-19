# P0 Chronological Static Scalar Qualification

19 November 2026 UTC; baseline `98a9155`. Scope follows the
[admission](EVENT_CHRONOLOGY_SCALAR_ADMISSION.md) and
[approved P0--P3 plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3).
Machine evidence: [index](event_chronology_scalar_result.json).

## What Is Implemented

`run_compiled_tape_score` now uses the same V4 chronological Python/Rust account
owner and bounded static driver as public audit. It retains the existing online
score, not dense accounting paths, pandas reports or a second financial replay.
Explicit opens, full prepared calendar, source/primitive agreement, valid window
clocks, finite account overrides, capabilities and runtime limits are checked.
Exact expiry and opening/path profile are distinguished by a separate timing
fingerprint; it is explicitly not a complete account/WFO cache identity.

No new account engine, Numba financial kernel, native typed-template version,
optimizer, default promotion or performance claim is introduced. Command binding
currently recompiles primitive inputs once for validation; input preparation and
bounded native projections still have costs. Low output retention is not a
claim of constant total memory or one whole-tape FFI call.

## Measured Results

| Evidence | Result |
| --- | --- |
| Final current source/cold suite | 300 tests PASS; architecture PASS |
| Requests / actual accounts | 98 / 96: 48 Python and 48 Rust |
| Expected unsupported requests | Two Rust scoped-cancel requests rejected before account creation |
| Scalar versus audit | 47 pairs; full numerical score, terminal inventory, fees, funding, turnover, IM/MM and lifecycle counters agree |
| Independent accounting | 47 dense audits reconciled from actual fills, marks and costs; liquidation allocation kept explicit |
| Cross-backend views | 46 matched audit/scalar pairs; no unsupported native scope counted as parity |
| Additional exact GTD checks | Two native scalar accounts with complete raw outputs and independent expected amounts |
| Future mutation | Earlier 18 daily observations/events unchanged on both backends; later live-account outcomes change |
| Native artifact | Exact default-feature 0.4.4 wheel reused; zero producers/builds |
| Optimizer / financial retries | Zero / zero |

Opening controls retain998.48 after the solvent no-gap exit,618.632 for the long
gap and618.328 for the short gap. Actual opening maintenance failures and
insolvency still liquidate; this is not an always-exit-first workaround.
Both modeled paths, parent suffix, OCO, amend/replace/cancel, funding,
multi-symbol multipliers/leverage/fees, empty tapes and fresh mutable owners
are covered. These are small synthetic financial controls, not alpha economics
or venue matching calibration.

For the same limit-buy95 and bar opening100/high105/low90/close100, GTD expiry
at open means no fill and final equity1000. Expiry at close permits the preceding
path fill, leaves one contract and final equity1005. The old primitive bar-level
expiry fingerprint collides; the new timing fingerprints differ. The Rust
projection now initializes/resets the expiry counter and counts actual native
terminal expiry facts, including score retention. Raw native accounting is
unchanged.

## Correctness Findings And Limits

Python V4 must preserve campaign/cycle/level metadata used by cancellation;
stripping it for score could change which order is canceled. The matched control
retains the unrelated campaign: one fill and one cancellation.

The native primitive ABI does not encode CANCEL_ALL tag/tag-prefix or those
metadata filters. Static routes now reject before account creation; callback
dispatch rejects before identity mutation/native dispatch and retains the
unsubmitted commands and actual earlier owner. **Native scoped cancellation is
not implemented by this guard and remains OPEN.** The cold projection fixture
now uses an actually representable unfiltered cancellation; explicit negative
tests cover the unsupported filters instead of implying matching support from a
synthetic output DTO.

Streaming score-v1 intentionally excludes three additive cold-report fields.
The first oracle incorrectly demanded them and stopped after two complete
Python returns. Both packets and FAIL remain; cold recovery validates them
unchanged using the existing shared score/report assertion contract. A
provisional metric-source edit was withdrawn before further runtime; estimators
and V2/V3 score shapes are unchanged. The other requests continued without
replaying those accounts. Earlier210 and6 source executions remain in the cost
ledger; the final300 are the current fresh suite, not516 unique tests.

The final projection changes are a scope-guard relocation to the lightweight
order-protocol module and an expiry report counter. All94 earlier result objects
are cold rechecked; none contains an expiry fact needing retroactive repair.
The two new GTD accounts exercise the current producer. This is source-core plus
exact-native qualification, not a final installed core/native pair certificate.

## Remaining Work

V4 typed prepared runtime, Strategy IR, Numba support/explicit capability
disposition, Mode4/5/holdout continuity and complete request identities remain
required. Public multi-TP, venue profiles, native scoped cancel, authoritative
closed-outcome/win-rate reporting, performance/soak and final artifacts also
remain OPEN. `num_trades`/side hit-rate legacy scores are not closed-trade wins.
P0--P3,16.7 and16.8 are not closed by this result; no CI/push/release.

The machine index and host cleanup receipt retain exact source transitions,
all98 complete request/result-or-error packets,56 native batch outputs, original
failure, command costs and artifact hashes. Only this lane's inactive scratch is
disposable; no evidence, alpha/data, current environment or wheel is deleted.
