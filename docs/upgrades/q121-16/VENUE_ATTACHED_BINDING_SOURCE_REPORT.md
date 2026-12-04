# Attached Venue Binding Source Qualification

22 November2026 UTC. Baseline `b8da3eb`; approved P2/P3, no scope reduction.
[Admission](VENUE_ATTACHED_BINDING_SOURCE_ADMISSION.md) records the prospective
contract, budgets and retained guard/review corrections.

## Implemented

`OKXAttachedRuleV1` explicitly binds source revision and bitemporal applicability
to a venue profile. `VenueAttachedBindingV1` compiles a representable attached
subset into the existing native actual-fill bracket. Single TP uses share1/1;
split TP keeps fixed quotas/full activation. Static TP order/SL-limit geometry,
frozen-rule tampering, units/multiplier/minima, numeric account/symbol/settlement,
task/profile and window are checked before execution. Actual-fill/VWAP direction
and lifecycle/accounting still belong to native, not this adapter.

The optional keyword `venue_binding` on existing `backtest`/`simulate` reaches
only static native-currency orders. It neither rewrites the request nor adds a
financial transport/schema, engine or account. Result provenance includes the
binding and denies venue execution equivalence. None preserves the previous
financial execution path. Family/WFO/bar/feedback combinations fail explicitly.
Core/native versions, defaults, numerical accounting and Rust are unchanged.

## Evidence And Honest Limits

**497 distinct current source/method-body nodes**:73new attached nodes after
review repairs and424unchanged legacy venue payload nodes. The original run
stopped at104PASS/1FAIL when a legacy lowering fixture tried importing the
facade, which this pure harness forbids. Its16endpoint-dependent nodes are
explicitly deferred, not reported PASS or removed from final qualification.
The successful continuation runs387remaining legacy payload nodes;37legacy
PASS nodes are reused by unchanged source. Original67attached PASS nodes were
invalidated by the review repair and replaced by73current nodes, not added.

Architecture PASS. All pure runs retain collection, per-node progress, JUnit,
source pins, original FAIL and no-finance guards. Registered method stubs check
actual caller/adapter bodies without executing any account. No native module,
financial account, optimizer, JIT/build or new financial study was run.
These are not installed endpoint or actual attached-lifecycle witnesses.

Independent read-only review found two concrete gaps before runtime: native
TP ordering/stop-limit direction and reused-rule provenance. Both have guards
and negative tests; actual-VWAP-relative validation is intentionally not guessed
from requested prices. Short fixtures now express valid short-side geometry.
The [official OKX source](https://www.okx.com/help/okx-announcement-on-optimizing-order-placement-for-order-attached-take)
was verified on22November; the publication day is not an exact rollout witness.
Caller-declared synthetic/counterfactual vintages are not historical venue proof.

## Required Next

Fresh-stage exact91e5aa78native, then separately admitted tiny attached full /
partial-cancel/split/prefix/accounting controls with full output before assertions.
No native rebuild is justified by Python-only binding. Close-All dynamic quantity
and ownership, generic/financial/async action completion authority, R04/R05 and
other16.7owners, and final affected core/wheel/sdist/installed docs qualification
in16.8remain mandatory. No CI/release/default promotion or whole-phase PASS.

Machine-readable [index](venue_attached_binding_source_result.json) and
[cleanup](../../maintenance/Q121_16_7_VENUE_ATTACHED_BINDING_SOURCE_CLEANUP.md)
are published only after host two-pass ownership/hash checks and exact inactive
scratch cleanup. Missing terminal custody is not a passing exit.
