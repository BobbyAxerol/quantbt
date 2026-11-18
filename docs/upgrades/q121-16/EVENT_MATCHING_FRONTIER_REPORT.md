# Matching Frontier, Waiting-OCO And Executed Fill Order

18 November 2026 UTC. **SCOPED_PYTHON_SOURCE_PASS / NATIVE_COMPILED_AND_V1_PACKET_GAPS_RETAINED**.
[Admission](EVENT_MATCHING_FRONTIER_ADMISSION.md),
[ordering amendment](EVENT_MATCHING_FRONTIER_ORDERING_AMENDMENT.md),
[regression continuation](EVENT_MATCHING_FRONTIER_REGRESSION_CONTINUATION.md),
[machine index](event_matching_frontier_result.json),
[16.7/EXM plan](../../../upgrade/implement.md#q121-16-7).
Source baseline `2c1e697`. This fixes demonstrated Python matching/report
defects; it does not complete EXM-02,16.7,16.8 or authorize CI/release.

## Original-Route Findings

Twelve original Python public controls, three scenarios x V2/V3 x static/
reactive, were executed and saved before source changes. Ten disagree with
literal registered expectations; two reactive waiting-OCO controls already
agree. No prior optimizer, research study or completed account was rerun.

| Finding | Actual before patch | Corrected contract |
| --- | --- | --- |
| Child slot before parent | Child missed the filling parent's bar and executed at bar 2, parent at bar 1. Static public tuple could additionally show child before parent. | Both eligible market orders execute in bar 1, parent then child. |
| Already-active peer | Newly activated child executed ahead of a peer that was already active, consuming inventory and canceling the peer. | Initial active frontier drains before its newly appended children; parent then peer, child canceled reduce-only. |
| Waiting OCO | Static OCO left a waiting sibling alive. A later parent activated it, causing an extra fill at bar 3; final position1, fees0.12, equity19,999.88. | Waiting sibling canceled at bar1, cannot resurrect. Peer/later parent fill at bars1/2; final position2, fees0.08, equity19,999.92. |
| Public/compact fill ordering | Static result followed command slots, including later-bar-first and child-before-parent artifacts. | V2/V3 derive exact order from FILL events; per-command terminal report remains in command order. |

The OCO correction does not universally reduce exposure: this fixture correctly
retains two entries because the canceled sibling must not close one. Correct
inventory/accounting, not a desirable economic sign, determines the verdict.

## Method And Exact Scope

Six synthetic hourly bars from2026-01-01, one BTC symbol at100, high101/low99,
volume1,000, capital20,000, leverage3, one-contract commands, one-way fee0.0004,
slippage0, funding off. V2 uses its declared close; V3 its declared open.
Static uses `run_order_commands`; reactive uses actual strategy callbacks,
single-pass/native-trace with zero static audit replay. Long/short mirrors are
tested independently. Flat prices isolate identity/activation/cost errors;
this is `TINY_DOMAIN` qualification, not alpha economics or a WFO study.

The 48 post-patch matrix cells are long/short x V2/V3 x static/reactive x:
child-before-parent, already-active peer, nested reverse-ordered child chain,
waiting-OCO, sibling-OCO, and untriggered parent. Assertions cover exact fill
IDs/bars/prices/quantities/fees, terminal position/equity, cancellation and
callback-visible fills. Static compact-ledger order must agree with execution.
These are market-parent/legacy-model controls, not proof about pre-entry OHLC
extrema after an intrabar limit/stop parent.

For each filled one-contract order at100, fee0.04; flat-price terminal equity
is `20,000 - 0.04 * fill_count`. Nested children all execute in the same phase;
untriggered parent yields no fill or premature child. Default risk checks,
full-versus-first activation, V2/V3 prices and public endpoint names stay.

## Implementation

- Static [kernel](../../../src/quantbt/core/event.py) uses a reusable bounded
  command-slot queue. Capture active priority after commands, append newly
  activated children, drain once per eligible slot; no unbounded restart scan.
  OCO covers pending active and waiting siblings.
- Python [reactive owner](../../../src/quantbt/backends/native_event.py) follows
  the same frontier and pending-state guard, matching the existing Rust
  session's documented queue contract. Rust was inspected, not executed here.
- A focused [fill-order helper](../../../src/quantbt/backends/native_event_fill_order.py)
  validates complete, unique, in-range and bar-consistent FILL-event coverage.
  Missing evidence fails clearly instead of guessing same-bar order. V2/V3
  fill tuples/compact ledger use that index. Legacy V1 uses stable fill-bar
  order with existing same-bar command priority.

This changes financial paths in the demonstrated Python bugs and reporting
order where slot order differed. It is not a performance-only/financial-
unchanged claim. Matching diagnostic scans count frontier construction and
queue visits; no speedup is inferred from them.

## Tests, Original Outputs And Retained Failure

| Population | Result / limit |
| --- | --- |
| New matrix |48 PASS. |
| New cold fill-order/negative/immutability tests |17 PASS. |
| Existing regression before harness stop |37 PASS, source unchanged and not rerun. |
| Source remainder |9 PASS, selected by exact collect/JUnit node reconciliation; zero financial calls. |
| Current source total |111 unique PASS, architecture PASS; no skipped source nodes. |
| Installed-native registry node |One original FAIL retained: `_quantbt_native` import blocked before load. Deferred to native/installed qualification, not source PASS or waived. |
| Captured public returns |90 complete objects:12 before,48 matrix,30 regression; hashes/lossless archives verified. No captured financial errors/retry. |
| Additional legacy V1 comparison |One source-derived completed V1 call in an equality test was outside the two-method capture wrapper. Assertions passed, but standalone original V1 public packet was not retained. Do not call it full V1 packet qualification or rerun it merely for an archive. |

Source tests use interpreted Numba bodies with JIT disabled. No native module
loaded, native session, compilation/build, optimizer, network or private alpha.
The 90 captured calls plus one source-derived V1 comparator are **not measured
physical-account-start or complete six-counter proof**. New source/native/
installed witnesses must respect dependency invalidation and the retained V1 gap.

## Resources And Custody

All guarded commands, including the failed native-roster regression, total
31.253627213882282 seconds; observed peak command-tree RSS181,329,920 bytes.
Closeout timings are separate, within the original900-second/two-hour budget.
No performance promotion. Retained at cleanup4,259,840 bytes/64MiB.

Host cleanup checked188PIDs/86,156protected paths, read back1,058,158,724 bytes
and reconciled exact original source/document preimages. Empty inactive scratch
directories only:0files/links deleted, scratch0, observed free delta+8,192 bytes
(not net task saving). All original source, packets, failures, exact artifacts,
private data, environments and dependencies remain. Final custody follows
publication; no unrelated services/cache were stopped or deleted.

## Mandatory Remaining Work

1. Compiled Numba and exact native/artifact/installed parity remain required;
   the deferred installed registry node must run there. Retain the previous
   named-path source correction and qualify both changed execution paths.
2. Late attachment needs authoritative ever-filled/full-fill facts independent
   of optional audit retention, with amend/alias/partial-fill identity and
   bounded owner lifetime. A terminal `FILLED` status is not sufficient proof
   of full demand; current retirement removes the needed state.
3. Preserve stop-limit ambiguity history separately from the eventual fill's
   current ambiguity code. Existing eventual-fill zero is intentional, not a
   reason to overwrite it with a historical enum. No-fill/cancel/expiry history,
   adapters, missing-versus-zero and reset proofs remain required.
4. Intrabar-parent protection chronology, same-bar TP/SL and declared OHLC
   ambiguity still need their original-route contracts/tests. Generic command
   order is not automatically stop-first or OKX venue conformance.
5. Implement realized-net-PnL closed-outcome production and official metrics/
   display migration, without renaming bar hit rate as trade win rate.
6. Finish original16.7work/scored-bar/leaf authority, strict Mode1, Carry
   dependency/public-return/work and distinct owner lifetimes, then16.8final
   source/artifacts/installed/310-record/96-WP/docs/privacy/handoff. Prior gaps
   and accepted fidelity limits remain; no complete/release-ready claim.
