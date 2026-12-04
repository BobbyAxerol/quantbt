# Bounded Native Chronology: Public Accounting And Ownership

19 November 2026 UTC. Baseline `187153f`. Status:
**BOUNDED_STATIC_RUST_CONTROLS_QUALIFIED / FULL_P0_AND_P1_P3_OPEN**.
This implements the transport part of the
[approved P0 correction](../../../upgrade/implement.md#q121-16-7-execution-p0-p3)
under [admission](EVENT_CHRONOLOGY_BATCH_ADMISSION.md). It is not a new research
phase, general performance certificate, or release approval.
Machine evidence and cleanup: [index](event_chronology_batch_result.json).

## Financial Meaning

The static public V4 route now advances bounded chunks in the existing Rust
account owner, using the same committed single-step transition. Python compiles
and projects facts; it does not run a second matching/accounting engine. A chunk
never exposes future account state to a strategy callback; callbacks retain
their previously qualified single-step route.

Capital 1,000; entry 19 contracts at 100; multiplier 1; leverage 2; maintenance
ratio 0.005; one-way fee 0.0004. Entry fee is 0.76, leaving 999.24.

| Case | Independent Expected And Observed Equity | Interpretation |
| --- | ---: | --- |
| Exit at open 100; later high 160 / low 40 | 998.48 | A solvent opening exit is not canceled by adverse prices occurring later. Both long/short and both declared paths pass. |
| Long exit at open 80 | 618.632 | Opening equity 619.24 exceeds maintenance 7.60; negative free initial margin alone cannot block the reducing exit. |
| Short exit at open 120 | 618.328 | Opening equity 619.24 exceeds maintenance 11.40; the same reducing-exit rule applies. |
| Long open 47.6 / short open 151.9 | 0 | Positive equity below opening maintenance still liquidates before an ordinary exit. |
| Long open 40 / short open 160 | 0 | Genuine opening insolvency still liquidates under the declared zero-equity convention. |
| Long A at 100, exit 110; short B at 100, exit 90 | 1019.84 | One shared account, four actual fills, net PnL 20 minus fees 0.16. |

Additional saved public controls preserve actual parent/child suffix handling
(95 entry, 116 child exit), OCO cancellation, amend/replace/cancel-all, anonymous
identities, eligible-fill minimum notional and funding on actual exposure. A
trigger is not treated as a fill. These are execution/accounting controls, not
alpha profitability or venue-calibrated execution.

## Verified Scope

| Layer | Evidence | Scope Of Claim |
| --- | --- | --- |
| Source/cold | 421 unique passing nodes: 284 retained unchanged, 136 continuation, one additional oracle witness; architecture/product generation/scoped Rust format PASS | A dependency-checked union, not a fresh 421-node single run. |
| Rust | Engine 605, execution 67, domain 35, FFI 169: 876 named tests PASS | Full exact-binary rosters; includes 15 bounded-batch test functions, with their internal subcases not counted as separate nodes. |
| Artifact | One default native wheel, SHA-256 `f87b36d2113966c1c6e6bc582aa5d62ebac52e1d042f58190caa88a5cb7891c5` | RECORD/origin/product/capability handshake on fresh isolated native staging with current source core, not installed core wheel/sdist qualification. |
| Public runtime | 29 unique new static accounts, all returned successfully; 36 recorded execution boundaries | Opening-risk matrix, 16/17/33-bar boundaries and report levels, lifecycle, two-symbol controls, fixed-tape future-suffix pair. |
| Ownership | Four additional direct runs: two fresh physical sessions and two resets | Whole versus segmented traces, exact IDs above float precision, detached getters and reset invalidation match. |
| Cold audit | All 33 account outputs checked without replay | Full captured inputs/native outputs/public objects retained before financial assertions. |

`advance_chronological_v1` owns copied inputs before one GIL release, advances
1..16 bars with at most 4096 command rows, and retains all requested step/order/
journal facts. Combined output is limited to 100,000 normalized tuple cells;
overflow retains committed output and stops rather than truncating or retrying.
Malformed input is rejected before mutation. Cancellation/uncertain/output-error
states and reset are covered by native tests. Existing bars exceeding 4096 rows
retain the explicit native single-step compatibility transport; its dispatch is
source-tested, not an additional large public runtime certificate in this lane.

The suffix pair preserves the first 17 bars of equity, fees, funding, positions
and margin, plus the fixed order lifecycle. It is **not** a learned-strategy,
diagnostics/search/selector or whole-WFO causality proof. Thirty-three bars need
three execution boundaries in this transport; that count is not a speedup ratio.

## Failures And Reuse

The first source run retained 284 PASS and one fixture import ERROR: its synthetic
module had the wrong package depth for existing relative imports. Only fixture
names changed; the unchanged passing modules were reused and 136 remaining
nodes passed. Read-only review then caught a harness local variable shadowing the
fixture-request function; it was corrected before any account, with a separate
positive/negative oracle test. A mistaken attempt to reseal the original
registration was rejected by exclusive file creation; successor registrations
were used instead. The original FAIL/costs remain. No native build, successful
account or prior optimizer was retried. Prior 50 public, 20 raw and eight view
accounts were not rerun merely to refresh evidence.

## What This Does Not Close

- Full P0: remaining advertised prepared/compiled Numba/IR/public/export and WFO
  policy-continuity obligations require their own actual proofs or explicit
  supported capability boundaries.
- P1: shared actual-fill-relative levels/quantity budgets, independent multiple
  targets and protected runner integration are not supplied by batching.
- P2: effective-dated Binance/OKX translation and recorded lifecycle profiles
  remain separate work; modeled OHLC is not observed queue/venue execution.
- P3: official closed-net-outcome metrics/default display, the disclosed legacy
  CountOnly rejection-report issue, complete backend/retention/causal matrix and
  Mode4/5/holdout continuity remain open.
- V2/V3/defaults and the V4 clock bundle are preserved; no automatic promotion.
  Account remains gross-cross/netting with the declared last-risk/modeled-path
  limits. Arbitrary settlement clocks, isolated/hedge inventory and exchange
  liquidation fidelity are not certified.
- Remaining 16.7 performance/actual-work/resources and 16.8 final artifacts,
  installed consumers/docs/coverage/handoff remain required. No CI/push/release.

Next priority is shared bracket correctness, with outstanding P0 route gates
tracked explicitly; no further unrelated optimizer or performance tournament.
Host ownership/protected-hash cleanup receipts in the index close this bounded
lane only, not P0, the entire phase, or the continuing goal.
