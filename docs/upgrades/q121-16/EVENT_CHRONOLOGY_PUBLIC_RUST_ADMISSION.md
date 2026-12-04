# P0 Public Rust Adapter, Context And Full Result Integration

19 November 2026 UTC; baseline `b535498`. Continue the
[approved correction](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[guide13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan),
[ownership](../../architecture/execution-plan.md) and
[completion authority](COMPLETION_EXECUTION_CONTRACT.md).

## Contract Before Source Changes

1. Extend `RustReactiveSessionAdapter`, the existing backend/factory and public
   event-driven route. One Rust account owns money/orders/fills/risk. A focused
   Python projection consumes the already qualified typed step/order views;
   it cannot match orders, replay accounts or recompute PnL.
2. Preserve V4 policy hash and legacy V2/V3 registries/descriptors/defaults.
   Register an explicit-only experimental V4 workload through the shared product
   registry, with separate step/order-view capabilities and exact V4 descriptor
   validation. Do not bypass the promotion resolver or auto-promote the route.
   Generator may recognize V4 from its separate canonical sidecar; do not add
   it retroactively to the frozen lifecycle registry. A changed product hash
   requires regenerated metadata and one newly qualified native wheel; do not
   waive the old-wheel mismatch check.
3. Static commands and callbacks use the same adapter. Initial static Rust V4
   execution may use its declared per-bar session path, with zero Python
   strategy callbacks; it is not batched performance certification. Keep
   numeric co-runtime/IR/batched paths guarded until their exact contracts are
   implemented, and retain their required completion scope.
4. Validate profile/calendar/market/source identities before account creation.
   Quantize step/minimum quantity without future-close notional admission;
   native V4 applies minimum notional at the actual eligible fill point.
   Expiry uses the request's exact UTC nanoseconds, not legacy bar numbers.
5. Merge legacy spans and typed trigger/funding/liquidation facts by native
   insertion offsets, preserving phase order. Do not sort by bar timestamp,
   mistake a trigger for fill, or double-count semantic versus legacy events.
   Preserve fill reason/ambiguity, user lineage, actual costs and liquidation
   pre-zero witness. Command dispositions map exact local/source rows, not an
   order-ID guess for repeated cancel/amend commands.
6. Context and all existing report levels retain their declared fields. Native
   active views and terminal projections are actual facts; missing capture is
   unavailable, not a fabricated empty ledger or score0. Projection failure
   retains the actual stopped owner/raw payload and marks the public run
   incomplete without financial replay. Reset releases mutable projection
   state; no model/account/order/RNG is shared across candidates.

## Gates, Accounts And Resources

Disjoint routing/projection source writers then seal. Pure schema/projection/
route/old-wheel negatives, source compatibility and architecture first. Reuse
the unchanged native financial implementation by dependency identity. If the
product metadata changes, offline native units and one default wheel/RECORD/
origin/handshake qualification precede actual public controls.

At most128tiny public invocations total, prelaunch rejections reported separately
from native accounts: static/callback x score/minimal/standard/audit, both paths
and sides, opening gap/maintenance, partial reduction,parent/trigger/expiry,
funding, quantity minima, multi-symbol, future-data mutation, ownership/reset,
prepared/factory routes and export where supported. Reuse still-valid source
Python witnesses when identities match; do not rerun old optimizers,20raw-step
accounts or8order-view accounts. Capture complete input/result before assertions;
new failure retains evidence and stops, with bounded diagnosed successors only.
No hidden audit replay or economics/performance superiority claim.

Fresh4h from01:28:00UTC. Source commands<=600s; build/qualification<=1800s,
<=900s/build; controls<=600s/<=120s/account. One worker/numeric thread,
sourceRSS512MiB/native2GiB,availableRAM>=512MiB. Retained128MiB plus16MiB
publication,scratch4GiB,diskreserve5GiB+4240MiBwholeforecast. Native packet
256arrays/256KiBheader/4MiB,financialJSON256KiB/publicJSON2MiB; full capture
before cap checks, no dropped audit fields. Host custody/exact inactive scratch
cleanup precede local commit. No network,JIT,optimizer,CI,push or release.

Full P0/P1--3,16.7and16.8 remain required. This is not a scope reduction to
raw transport, minimal-only results or source-unit proof.

## Pre-Seal Native Transition Amendment

Source review identified information loss in legacy rows: CANCEL_ALL emits one
aggregate event after retiring Norders, and REPLACE emits one acceptance row
after retiring the old order. A public per-order lifecycle report cannot infer
which actual orders retired from request filters or a final empty book.

Add opt-in order-transition capture to the existing chronology owner, at actual
native insertion/amend/activation/retirement sites with current phase and
legacy event/fill offsets. Reuse the canonical arena/release/matching authority;
do not simulate those mutations in Python. Preserve step V1/order-views V1 and
their default cost. Native preimages are retained before edits.

New getter `chronological_order_journal_v1` has exact schema
`quantbt.native_event.chronology_order_journal.v1`,bundle fingerprint,committed
bar and optional tuple24 records. Record fields: event offset,fill offset,
phase,segment,fraction,event kind,status,actual order ID,symbol,side,type,working
quantity,limit,trigger,TIF,flags,parent,group,OCO,activation,waiting-parent,
source command index,actual filled quantity,reject code. Integer fields stay
i64,fraction/quantity/prices stay f64. No fabricated fills or fees. Distinguish
unrequested `None` from requested-empty `()`; keep detached data and reset/
transaction/checkpoint/error ownership. Enabling this output is explicit before
execution, separate from the qualified V1 capture setting.

Register separate capability `native_event_chronological_order_journal_v1` for
the public route. Its one already-admitted native producer includes this source
change and new product metadata, not a second wheel/retry. Public event counters
may normalize real order transitions (e.g.old+new replacement) but must keep
native legacy/semantic counters separately named; actual account fields stay
native-authoritative across report levels. Native packet caps remain unchanged.
