# P0 Typed Order Views

19 November 2026 UTC. **SCOPED_TYPED_ORDER_VIEWS_PASS; PUBLIC_RUST_FACADE_OPEN**.
[Admission](EVENT_CHRONOLOGY_ORDER_VIEWS_ADMISSION.md),
[machine evidence](event_chronology_order_views_result.json),
[approved plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3).
Baseline `661da42`; no optimizer, network, CI or release.

## Purpose And Contract

The public adapter needs actual working-order and command-completion facts.
A command accepted at admission is not necessarily a fill; an unknown target
is not a successful cancel; requested quantity is not executed quantity.

The existing `FullReactiveSessionCore` now supports:

- `set_chronological_order_views(capture_commands)` before execution.
- `chronological_order_views_v1(retain_active=True)` at the exact committed
  typed-step boundary. It cannot advance finance or native cursors.
- Separate capability `native_event_chronological_order_views_v1` and schema
  `quantbt.native_event.chronology_order_views.v1`.

The detached envelope contains the bundle fingerprint, committed bar, tuple14
active rows and tuple10 command dispositions. IDs/source indices stay integers,
including values above `2**53`. Dispositions retain each local command row,
original source index, action/IDs, acceptance/reject reason, actual cancellation
count and legacy-event span. Capture includes early rejects, empty CANCEL_ALL
and explicit unsupported-action rejections. It does not count those facts as
additional financial/lifecycle events.

Capture is opt-in. Old step V1 callers acquire no unconditional active-order
copy. Configuring capture false enables active views with dispositions `None`;
requested-and-empty is `()`, not unavailable. Once enabled, the initial
correctness implementation saves working-order views per commit; omitting them
from a getter response is not claimed to avoid that capture cost. Reset keeps
configuration but invalidates current snapshots. New profile configuration
clears the old view opt-in. Transaction/committed checkpoints preserve output
ownership and reject incompatible capture identity.

No second account, ledger, matching engine or PnL calculation was added. The
qualified step V1 envelope, V4 policy hash, V2/V3 financial conventions and
legacy defaults remain unchanged. Views are a separate read-only transport,
not a claim that the public Rust endpoint is already wired.

## Actual Evidence

| Gate | Result And Scope |
|---|---|
| Source DTO/harness | 52 tests PASS; no native/optimizer/JIT import in this gate |
| Rust units | 595 engine +67 execution +35 domain +148 FFI =845 unique qualified nodes; includes11 new order-view test functions |
| Artifact | One offline default release wheel; RECORD, exact origin, descriptor/capability and getter surface PASS |
| Actual controls | Eight fresh accounts,32 committed steps;32 complete input and32 output packets retained before assertions |
| Cold accounting/DTO | All eight saved accounts validated again without executing finance |
| Structure | Scoped formatting and architecture PASS; not whole-workspace formatting certification |

The final engine binary ran all595nodes. The unaffected domain/execution/FFI
binaries were reused after exact source-dependency verification: only the
engine's `cfg(test)` fixture changed during recovery. This is a per-crate
qualified union, not a fresh rebuild/rerun of every binary. Rust unit tests do
execute synthetic accounts; those are distinct from the eight direct controls.

| Control | Expected And Observed |
|---|---|
| Place then amend | Working quantity/limit2/80 becomes3/90; no invented fill |
| Cancel then empty CANCEL_ALL in one bar | Two accepted dispositions; cancellation counts1and0; no working order remains |
| Replace | One live replacement ID at limit90; old request identity is retained in disposition |
| Invalid PLACE then valid PLACE | Reject2then accepted; only the valid order works; local/source rows stay distinct |
| Unknown cancel/amend and empty CANCEL_ALL | Reject3,accepted-no-op,reject3; no phantom successful target action |
| Reduce-only request3against actual position1 | Exactly1fills; no working residual or reverse exposure |
| Exact close expiry | Working GTD order disappears with EXPIRE evidence; no fabricated input command |
| Genuine opening liquidation | Submitted exit is not processed; dispositions empty, not an invented accepted/rejected order |
| Capture disabled | Working rows remain available; command capture explicitly `None` |

Eight accounts contain multiple related checks; table rows are not extra
accounts. Getter repetition, active retention on/off and reset were exercised
on the actual wheel. Largest combined output JSON was2,954bytes, within the
unchanged256KiB header cap. The previous20qualified accounts were not rerun.

## Failure And Cost Ledger

The first engine binary had594PASS/1FAIL because its new fixture wrongly
assumed an unknown parent must reject. Unknown-parent waiting is intentional.
The successor establishes parent999as terminal without a fill, then tests the
original expected parent rejection. No runtime predicate or reject code changed.
The failed source/binary/log remains; see the
[fixture continuation](EVENT_CHRONOLOGY_ORDER_VIEWS_FIXTURE_SUCCESSOR.md).

The controller also dispatched two independent unit targets after observing
that failure, before diagnosis. Their215PASS results and all costs remain; no
wheel or direct account launched at that point. The corrected engine gate was
required before the single producer and all actual controls. This is retained
operational evidence, not a clean initial chain or a waived financial gate.

Guarded commands consumed374.19seconds, including failed/continued units;
sampled peak owned RSS was1,325,449,216bytes during compilation. Setup and
mechanical formatting have separate receipts. These are costs, not speedup
measurements. Exact binaries, wheel, packets and every FAIL remain after host
cleanup; custody/resource details are in the machine index.

## Remaining Work

The existing public Rust adapter still needs to consume these views, merge
phase/trigger/funding/liquidation facts into complete results, and preserve
callback context and command outcomes across report levels. Full static,
callback, canonical/retention/export, compiled Numba, WFO and installed-pair
qualification are still required. Do not remove the public guard prematurely.

Pre-seal review also identified the historical count-only terminal helper
returning0for a last reject code. This lane deliberately uses a separate
completion accessor without changing that legacy report path. P3must audit
and resolve the affected public reporting behavior; it is an open source risk,
not an accepted waiver or an executed public counterexample.

P0/P1--3, original16.7performance/telemetry/Carry/soak and16.8remain open. No
automatic default promotion, phase acceptance, CI or release is authorized.
