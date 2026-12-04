# P0 Versioned Chronological Preparation Result

19 November 2026 UTC; baseline `57bc165`.
[Admission](EVENT_CHRONOLOGY_TEMPLATE_ADMISSION.md),
[index](event_chronology_template_result.json),
[approved plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3).

## Implemented Boundary

The execution crate now has immutable `NativeChronologicalTemplateV2`, separate
from legacy template/request V1. It binds the canonical market/instrument/account
inputs to an explicit chronological profile and minimum notionals. Construction
does not create an account; `fresh_session()` creates the existing `FullSession`.
There is no new financial engine, dummy legacy contract or mutable state inside
the template.

The shared engine `ChronologicalPreparationV1` validates the declared window
once. Installation requires the same immutable market owner, absolute range,
slippage and pristine session, then shares the validated clocks/minima without
rescanning the full OHLC tape. The ordinary untrusted setter still validates.
This removes duplicated preparation in this new path by construction; no wall
time speedup or whole-WFO performance certificate is claimed.

Market, clock and rule storage is shared; account/order state is independent.
Nested windows retain correct absolute market offsets and local bar-zero
snapshot semantics. Clock equality compares visible values, not hidden
out-of-view buffers. Shared windows retain their source allocations: zero-copy
does not imply zero retained memory.

Policy fingerprints retain execution economics and omit the market window;
template fingerprints additionally include every visible opening/closing clock,
OHLC/volume/funding values, range and schema. V2 requires finite nonnegative
visible volumes. Changes outside the selected view do not affect its identity,
admission or financial results. This is not a complete strategy/WFO identity:
symbol/dataset bindings, schedule, parameters, optimizer and information rights
still belong to the surrounding request/planner.

## Actual Qualification

| Gate | Evidence |
| --- | --- |
| Full affected engine library | 637/637 PASS, none ignored or filtered |
| Full affected execution library | 106/106 PASS, none ignored or filtered |
| New preparation tests | 21 engine +15 execution named functions |
| Formatting / architecture | PASS |
| Offline compilation | Exact retained test binaries and complete rosters |
| Python/native public accounts | Zero |
| Wheel producers / optimizer / study reruns | Zero / zero / zero |

These Rust library tests do execute synthetic account transitions. They are not
743 independent economic experiments, nor installed/public runtime evidence.
All707 existing engine/execution tests ran alongside the36 additions; no old
financial study or successful unit run was replayed for recovery.

Named economic controls prove both modeled paths and sides: solvent next-open
exits leave998.48; long/short gaps leave618.632/618.328 including actual fees.
True positive-under-maintenance and insolvent openings still liquidate with
the original pre-zero equity and maintenance witnesses, no invented exit fill.
Min-notional admission reads the eligible opening price, not the later close.
Parent children cannot consume a high before the parent fill. Exact raw UTC
expiry distinguishes open and close phases; close funding uses the already
entitled position before the tied fill. Reset and fresh accounts retain policy
and shared input storage, not another account's positions/orders.

Pure/configuration controls cover malformed public market dimensions, overflow,
empty/reversed/out-of-range windows, interior clocks and envelopes, funding,
minima, account inputs and visible volume. Source copy-on-write cannot mutate a
published preparation. Wrong owner/range/slippage and non-pristine sessions
reject before installation. V1 still rejects code4 and its fingerprints stay
unchanged before/after V2 preparation and raw execution.

## Retained Failure

The first compile stopped because the new pristine helper used `&self` while
`runtime.ensure_ready()` requires a mutable receiver. Correcting that signature
does not remove the guard or change its financial predicate. The failed compile,
source preimage and6.31seconds cost remain; it ran no unit tests. The successor
compiled successfully, then all743 nodes executed once. No account/test failure
was retried or relabeled PASS.

## What Remains

This closes a library preparation foundation, **not the full prepared runtime**.
The typed exact-expiry request/command transport, FFI/schema/capability handshake,
Python prepared cache, IR/WFO consumers and installed qualification are still
required. `OrderCommandV5.expire_bar` cannot represent an exact UTC expiry, and
legacy V1 must not be weakened to accept code4. The changed engine source also
requires a later matching native artifact before claiming current native/public
qualification; no wheel was built here.

Native scoped cancel, public multi-TP, venue profiles, authoritative closed
outcome/win-rate reporting, performance/soak and the remaining16.7/16.8 gates
remain OPEN. No CI/push/release or default promotion. Cleanup retains exact
executed binaries, logs, rosters, source/preimages and failures, deleting only
the registered inactive scratch after host ownership and protected-hash checks.
