# Account-Position Close-All Source Qualification

22 November2026 UTC, baseline `1013a77`. Approved P2/P3, still within
Q121-16.7. [Admission](CLOSE_ALL_SOURCE_ADMISSION.md) froze the conventions
before implementation. **Source-only, not native/account/runtime PASS.**

## Implemented Contract

Quantity-free `AccountPositionCloseAllTaskV1` and whole-position mandate,
explicit `ExecutionAlgorithmBundleV2`, new content-specific capability
`order_account_close_all_v1`. Legacy bundle V1shape is unchanged. Old wheels
must reject this request before account construction; no dummy place template,
requested lots or client-received inventory is used to resolve quantity.

The focused native state reads committed `(account,instrument)` position during
the eligible observation transition, latches once before a later wake, and
submits one ordinary close-only market IOC child through existing scheduling,
risk, filters, matching, fees and canonical accounting. Separate state/identity
is not another ledger. No automatic retry/enlargement/unrelated-order cancel.
Pre-arm observations are not replayed, deadline is exclusive, flat/wrong-side
has an explicit no-child disposition. Competing reducing commitments and
external position/correction/controller ingress are guarded. Multiple symbol
aliases cannot authorize two tasks over the same physical net position.

Mandate declares whole account/instrument inventory, not campaign ownership;
numeric revisions/bindings/windows and digest format validate in native as
well as SDK. Fingerprints are caller provenance, not external authentication.
First profile is explicit modeled Binance-style net/cross positive-linear
last/mark conditional market, not venue execution equivalence. Internal
close-only enforcement does not become Binance payload `reduceOnly`.

The existing public static financial-order route exposes bounded detached
native task snapshots in metadata; strategy/feedback public routing rejects.
Trigger, child, terminal quantity/status and financial completion are distinct.
No net-PnL/action completion or winrate is inferred from this state.

## Verified And Not Yet Verified

**697 current Python source/transport/contract/method-body nodes PASS**,
architecture and targeted Rust formatting PASS. Source guards show no real
native import/account/optimizer/build. A first695-node PASS roster remains;
the later697-node run replaces it after adding two method-level stub proofs,
not1,392new observations. Stub native snapshot5versus opening inventory2only
proves adapter transport, not actual native quantity resolution.

**31new Rust tests are authored NOT_RUN**:10pure state,15owner/lifecycle and
6ingress fixtures. They cover five-versus-received-two, source/direction/timing,
partial/no liquidity, no retry/growth, pending exit, same-timestamp ordering,
capacity rollback, retention, physical aliases and legacy absence. Neither
Rust syntax formatting nor Python tests prove these native assertions.

Independent writer review corrected numeric-ID/clock/digest alignment before
sealing and strengthened native pre-account ingress. One manual multi-file
patch was rejected for stale documentation context before mutation, then
reapplied only after checking source. No financial/test FAIL was hidden or
account rerun. All new source remains unpublished; versions/defaults unchanged.

## Mandatory Next Gates

Offline Rust compile/tests and affected shared-engine/FFI regressions; native
source-output build seal, RECORD/ELF/origin/capability26 and snapshot/getter
ownership; tiny actual public Close-All accounts with full money/clock and
retention/counterexample reconciliation. Do not reuse old91e5aa78as execution
of this new source. Empty-task constructor/dispatch changes also require
dependency-scoped legacy accounting/performance verification, not a global
financial-unchanged claim. Existing completed research is preserved, not rerun
merely to obtain newer receipts.

Generic/financial/async action completion, R04/R05/other16.7owners and final
16.8core/wheel/sdist/installed/docs/privacy remain required. No CI/release or
whole P2PASS. [Index](close_all_source_result.json) and
[cleanup](../../maintenance/Q121_16_7_CLOSE_ALL_SOURCE_CLEANUP.md) require
terminal host two-pass hash/PID/FD/maps custody, exact inactive scratch cleanup
and a local commit. Missing terminal custody is not a successful source exit.
