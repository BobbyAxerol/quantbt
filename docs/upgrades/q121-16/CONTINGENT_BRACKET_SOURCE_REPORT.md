# P1 Shared Resolution And Actual-Fill Basis

19 November 2026 UTC. Baseline `22ef29c`. Status:
**SHARED_RESOLUTION_AND_CORE_FILL_BASIS_QUALIFIED / FULL_P1_OPEN**.
This follows [admission](CONTINGENT_BRACKET_SOURCE_ADMISSION.md) and the
[approved P1 plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3).
Evidence/cleanup: [index](contingent_bracket_source_result.json).

## What Changed And Why

Two prerequisites for actual-fill-driven multiple targets are now implemented:

1. Pure shared Python/Rust specs distinguish absolute ticks, tick distance and
   fractional distance, with explicit existing rounding. Target quantities are
   fixed lots or fractions of the same actual eligible Q0; floor dust remains
   runner quantity. Exact share totals and allocations cannot oversubscribe.
   These functions do not post money, reserve orders, infer a price path, or
   choose activation policy for a caller.
2. The existing generic Rust account session can opt into accepted-revision
   actual-fill basis: cumulative actual quantity, first execution price,
   quantity-weighted price sum and fill count. Average execution price derives
   from those facts, not signal close, requested demand or a later mark. Unfilled
   orders have `None` first/average prices, not invented zero execution prices.

Default capture stays off, with no extra per-revision basis column or fill
arithmetic. Captured basis is separate from optional trace retention. Aliases
may rebind, but a campaign can retain its accepted revision index; replacement
cannot rewrite that prior revision. Retry/abort, committed checkpoints and
reset include the facts. Checkpoint capture-profile mismatch rejects before
restoring financial state. No new financial ledger or strategy callback.

The generic owner's quantities and basis remain floating contract values; this
does not convert it into the separate exact-lot/native-currency account. The
resolver's integer tick/lot domain requires an explicitly qualified grid/anchor
handoff before route integration. VWAP here excludes fees; fees remain with
accounting and are not silently included in an execution-price anchor.

## Concrete Expected Values

| Control | Expected And Observed | Meaning |
| --- | --- | --- |
| Actual anchor110, long stop10% / profit20% | 99 / 132 | Submitted/signal100 does not determine fill-relative levels. |
| Same actual anchor, short | 121 / 88 | Direction is explicit; negative or rounded-to-zero prices reject. |
| Actual4@100 +6@110 | Quantity10, first100, weighted sum1060, VWAP106, two fills | Native partial-fill execution, not requested-demand arithmetic. |
| Actual7, four20% target quotas | 1 / 1 / 1 / 1, runner3 | Each quota uses the same Q0; floor dust is not lost or silently renormalized. |
| Submitted exit10, actual reduce-only fill7 | Basis quantity7 | No child entitlement from unfilled requested quantity; terminal partial remains distinct from full demand. |
| Market slippage1%, reference100 | Buy101 / sell99 | Actual execution price is retained on both entry/exit sides. |
| Rejected order | Quantity0, first/average price unavailable | Accepted revision and actual execution remain distinct. |

Exact/nonexact fractional tick rounding, checked int64/symmetric-i128 limits,
ratio cross-cancellation, 64-target limit and oversubscription hidden by floor
rounding have independent expected-value/property cases. These are mathematical
and core execution controls, not alpha profitability or exchange calibration.

## Actual Verification

| Layer | Result | Qualification Scope |
| --- | --- | --- |
| Python source/cold | 305 PASS: 126 new contingent cases +179 existing numeric regressions | One fresh full run, with eager facade/native/JIT/optimizer imports blocked. Frozen copy/pickle and bounded independent Fraction properties included. |
| Rust exact libraries | Domain48 +engine616 +execution67 =731 named tests PASS | Fresh complete retained binary rosters, no failed/ignored/filtered nodes. Includes13 new resolver tests, eight store tests and three core integration test functions. Internal loop subcases are not additional named nodes. |
| Source gates | Architecture and scoped Rust format PASS | No architecture threshold changes or financial-default relaxation. |
| Compatibility | Captured/disabled financial paths match in the registered core controls; retention0/full produce the same basis | Scoped financial equivalence, not a blanket all-backend or performance certificate. |
| External runtime/artifact | No Python financial execute/session calls, wheel build, optimizer or study | Rust library tests do execute synthetic financial transitions. They are not public/installed endpoint accounts. |

No failed command or financial retry occurred in this lane. Serial offline
execution followed disjoint source writers; no test ran while a source writer
was active. Full logs/binaries, source pins and command resource receipts remain.

## Required Integration Still Open

- Connect these contracts/facts to the shared bracket campaign state and the
  compiled multi-TP intent route. There is no new public `intrabar_multi_tp`
  endpoint in this result, and no newly advertised native capability.
- Actual TP1 must leave TP2--4 and correctly sized runner protection alive.
  Working/cancel-pending commitments, stop arbitration, partial/late fills,
  child rejection and unsupported combinations need actual lifecycle controls.
  A quota calculation alone does not create continuously reserved protection.
- Resolve activation and Q0/VWAP freezing at declared phases. Carry an entry's
  policy/revision through fold boundaries; do not reinterpret it with new params.
- Qualify appropriate Python/Numba/Rust/public/WFO/holdout routes and affected
  artifacts. The earlier native wheel remains evidence for its prior source;
  it is not a certificate for this new opt-in basis or future multi-TP request.
- Remaining P0 routes, P2 venue profiles, P3 closed-net-outcome official metrics,
  original16.7 performance/work/resource gates and16.8 remain open. No CI,
  push, release, automatic promotion or live trading authority.

Host custody and exact inactive scratch cleanup are recorded in the index;
sources, dependencies, prior evidence, binaries and artifacts are preserved.
This closes only the registered source/library integration, not P1 or the goal.
